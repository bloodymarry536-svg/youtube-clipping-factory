import json
import unittest
from app.niche import wan_metadata_evidence as w


def sample_source(size="large"):
    return (f"@spaces.GPU(duration=get_duration, size={size!r})\ndef generate_video("
            + ", ".join(w.ARGS + ("progress",)) + "):\n    pass\n"
            + "\n".join(repr(s) for s in w.MODELS + (w.LORA,))).encode()


def schema():
    return {"named_endpoints": {"/generate_video": {
        "parameters": [{"parameter_name": n, "component": c} for n, c in zip(w.ARGS, w.COMPONENTS)],
        "returns": [{"component": "Video"}, {"component": "Slider"}]}}}, {
        "dependencies": [{"api_name": "generate_video", "id": 7, "inputs": list(range(9)),
                          "outputs": [10, 11]}]}


class WanMetadataTest(unittest.TestCase):
    def test_source_size_and_estimate(self):
        for size, multiplier, cost in (("large", 1, 40), ("xlarge", 2, 79)):
            s = w.source_summary(sample_source(size))
            self.assertEqual(s["documented_quota_multiplier"], multiplier)
            self.assertFalse(s["deployed_source_attested"])
            self.assertEqual(w.reviewed_portrait_estimate(multiplier), cost)
        with self.assertRaises(ValueError):
            w.source_summary(sample_source("unknown"))

    def test_schema_strict(self):
        a, b = schema()
        self.assertEqual(w.schema_summary(a,b)["fn_index"], 7)
        a["named_endpoints"]["/generate_video"]["parameters"].reverse()
        with self.assertRaises(ValueError):
            w.schema_summary(a,b)

    def test_metadata_is_not_license_clearance(self):
        r = w.model_summary({"id": w.MODELS[2], "sha": "a"*40,
                             "siblings": [{"rfilename": w.LORA}],
                             "cardData": {"license": "apache-2.0"}}, w.MODELS[2])
        self.assertTrue(r["exact_lora_listed"])
        self.assertFalse(r["cleared_for_use"])
        self.assertEqual(r["declared_license"], "apache-2.0")

    def test_get_rejects_unapproved_urls_and_no_redirects(self):
        with self.assertRaises(ValueError):
            w.get(w.SPACE_HOST + "/gradio_api/queue/join", token="mock")
        self.assertIsNone(w.NoRedirect().redirect_request(None,None,None,None,None,"https://example.com"))

    def test_collect_no_credentials_to_public_metadata_and_never_submits(self):
        a, b = schema()
        calls = []
        def fake(url, *, token=None):
            calls.append((url,token))
            if url == w.HUB+"/api/spaces/"+w.SPACE:
                return json.dumps({"id": w.SPACE, "sha": "a"*40}).encode()
            if "/raw/" in url:
                return sample_source()
            if url.startswith(w.HUB+"/api/models/"):
                return json.dumps({"id": url.split("/api/models/")[1], "sha": "b"*40}).encode()
            return json.dumps(a if url.endswith("/info") else b).encode()
        r = w.collect("mock", fake)
        self.assertIn("schema",r)
        self.assertFalse(r["submit_allowed"])
        self.assertEqual(r["generation_calls"], 0)
        self.assertEqual(r["reference_uploads"], 0)
        self.assertEqual(len(calls), 8)
        self.assertTrue(all(token is None for url,token in calls if url.startswith(w.HUB)))
        self.assertTrue(all(token == "mock" for url,token in calls if url.startswith(w.SPACE_HOST)))
        self.assertNotIn("mock", json.dumps(r))

    def test_errors_hold_and_do_not_leak(self):
        def fail(*args, **kwargs):
            raise RuntimeError("mock-secret")
        r = w.collect("mock-secret", fail)
        self.assertIn("space_source_unverified",r["holds"])
        self.assertIn("live_schema_unverified",r["holds"])
        self.assertFalse(r["submit_allowed"])
        self.assertNotIn("mock-secret",json.dumps(r))

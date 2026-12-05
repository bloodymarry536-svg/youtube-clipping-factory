from app.niche.editorial_media import editorial_title_ok, has_caption_line


def test_editorial_metadata_blocks_games_and_train_cabs():
    assert not editorial_title_ok("PAC-MAN and the Ghostly Adventures 3DS Gameplay Video")
    assert not editorial_title_ok("Cab interior of Via Rail Siemens Venture Cab Car 2310")
    assert not editorial_title_ok("Go driving with the self-driving car assistant")
    assert editorial_title_ok("Heavy snow on the winding road")
    assert editorial_title_ok("Art Galleries in Odisha, India")


def test_caption_screen_requires_several_confident_words_on_one_line():
    header = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
    first = "5\t1\t1\t1\t1\t1\t10\t20\t24\t16\t91\tThis"
    second = "5\t1\t1\t1\t1\t2\t35\t20\t24\t16\t91\texhibition"
    third = "5\t1\t1\t1\t1\t3\t60\t20\t24\t16\t89\topened"
    assert has_caption_line("\n".join((header, first, second, third)))
    assert not has_caption_line("\n".join((header, first, second)))
    assert not has_caption_line("\n".join((header, first, second, third.replace("89", "20"))))
    assert has_caption_line("\n".join((header, first, second)), minimum_words=2, confidence=85)


def test_pursuit_screen_rejects_unrelated_escorts_and_crashes():
    assert not editorial_title_ok("Police escort down 3rd Street", pursuit=True)
    assert not editorial_title_ok("Motor vehicle crash response", pursuit=True)
    assert not editorial_title_ok("Applying a damaged car to a tow truck", pursuit=True)
    assert editorial_title_ok("A vehicle exiting a police pursuit", pursuit=True)
    assert editorial_title_ok("Motor vehicle crash response")

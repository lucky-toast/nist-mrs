from mrs.verify import compare


def test_whitespace_and_scripts_do_not_count():
    original = "<body><p>Hello\n   world</p><script>var x;</script></body>"
    regenerated = "<body><p>Hello world</p></body>"

    assert compare(original, regenerated).is_exact


def test_attribute_differences_count():
    report = compare('<body><p class="note">x</p></body>', "<body><p>x</p></body>")

    assert not report.is_exact
    assert report.structure.ratio < 1

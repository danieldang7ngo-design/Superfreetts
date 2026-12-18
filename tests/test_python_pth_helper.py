from superfreetts_addon import system_utils


def test_enable_import_site_uncomments_marker(tmp_path):
    pth = tmp_path / "python313._pth"
    pth.write_text("#import site\nLib\n", encoding="utf-8")
    assert system_utils.enable_python_import_site(str(tmp_path)) is True
    content = pth.read_text(encoding="utf-8")
    assert "import site" in content
    assert "#import site" not in content


def test_enable_import_site_returns_false_without_pth(tmp_path):
    assert system_utils.enable_python_import_site(str(tmp_path)) is False


def test_enable_import_site_leaves_file_without_marker(tmp_path):
    pth = tmp_path / "x._pth"
    pth.write_text("Lib\n", encoding="utf-8")
    assert system_utils.enable_python_import_site(str(tmp_path)) is False
    assert pth.read_text(encoding="utf-8") == "Lib\n"

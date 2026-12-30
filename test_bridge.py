from pathlib import Path
from bridge import channel_map, client_config, detect_ides, tailscale_ip


def _make_ide(base: Path, name: str, xml: str):
    options = base / name / "options"
    options.mkdir(parents=True)
    (options / "mcpServer.xml").write_text(xml, encoding="utf-8")


def test_detect_ides(tmp_path):
    _make_ide(tmp_path, "PyCharm2026.3",
              '<application><component name="McpServerSettings">'
              '<option name="enableMcpServer" value="true" />'
              '<option name="enableBraveMode" value="false" />'
              '</component></application>')
    _make_ide(tmp_path, "IntelliJIdea2026.3",
              '<application><component name="McpServerSettings">'
              '<option name="enableMcpServer" value="true" />'
              '<option name="mcpServerPort" value="64405" />'
              '</component></application>')
    _make_ide(tmp_path, "WebStorm2026.3",
              '<application><component name="McpServerSettings">'
              '<option name="enableMcpServer" value="false" />'
              '</component></application>')
    ides = detect_ides(tmp_path)
    assert [(i["product"], i["ide_port"]) for i in ides] == [
        ("IntelliJIdea", 64405), ("PyCharm", 64462)]


def test_channel_map_avoids_collisions():
    ides = [{"product": "A", "ide_port": 100}, {"product": "B", "ide_port": 101}]
    channels = channel_map(ides)
    assert channels[0]["proxy_port"] not in (100, 101)
    assert channels[0]["proxy_port"] != channels[1]["proxy_port"]


def test_client_config():
    config = client_config({"proxy_port": 64463}, "100.99.218.72", "D:/agent")
    assert config["url"] == "http://100.99.218.72:64463/stream"
    assert config["headers"]["IJ_MCP_SERVER_PROJECT_PATH"] == "D:/agent"


def test_tailscale_ip_parsing():
    class Result:
        stdout = "100.99.218.72\n"
    assert tailscale_ip(runner=lambda *a, **k: Result()) == "100.99.218.72"


def test_config_base_per_os(tmp_path):
    from bridge import jetbrains_config_base
    assert jetbrains_config_base("Darwin", tmp_path) == \
        tmp_path / "Library" / "Application Support" / "JetBrains"
    assert jetbrains_config_base("Linux", tmp_path).name == "JetBrains"


def test_token_persistent(tmp_path):
    from bridge import load_or_create_token
    path = tmp_path / ".bridge-token"
    first = load_or_create_token(path)
    assert first and load_or_create_token(path) == first


def test_client_config_includes_token():
    config = client_config({"proxy_port": 1}, "100.1.2.3", token="secret")
    assert config["headers"]["X-Bridge-Token"] == "secret"


def test_instance_lock_single():
    import gui
    first = gui.acquire_instance_lock(port=64599)
    assert first is not None
    assert gui.acquire_instance_lock(port=64599) is None
    first.close()


def test_vscode_config():
    from bridge import vscode_config
    config = vscode_config({"product": "PyCharm", "proxy_port": 64463},
                           "100.1.2.3", token="t")
    assert config["servers"]["pycharm"]["type"] == "http"
    assert config["servers"]["pycharm"]["headers"]["X-Bridge-Token"] == "t"


def test_manual_channel_roundtrip(tmp_path):
    from bridge import add_manual_channel, load_manual_channels
    path = tmp_path / "manual.json"
    add_manual_channel("VSCode", 6010, path)
    channels = load_manual_channels(path)
    assert channels[0]["product"] == "VSCode"
    assert channels[0]["ide_port"] == 6010


def test_whitelist_roundtrip(tmp_path):
    from bridge import load_whitelist, save_whitelist
    path = tmp_path / "whitelist.txt"
    save_whitelist(["100.1.2.3"], path)
    assert load_whitelist(path) == ["100.1.2.3"]

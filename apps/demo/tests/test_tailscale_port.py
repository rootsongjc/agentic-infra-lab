"""hack/tailscale_port.py: the demo's Tailscale port must not be handed out while it serves something else."""
import importlib.util
import pathlib

spec = importlib.util.spec_from_file_location("tailscale_port", pathlib.Path(__file__).parents[3] / "hack" / "tailscale_port.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

STATUS = {"TCP": {"8443": {"HTTPS": True}, "8444": {"HTTPS": True}, "8446": {"HTTPS": True}, "9000": {"TCPForward": "127.0.0.1:22"}},
          "Web": {"mac.tail1.ts.net:8443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:4180"}}},
                  "mac.tail1.ts.net:8444": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8088"},
                                                         "/socket.io": {"Proxy": "http://127.0.0.1:3102/socket.io"}}},
                  "mac.tail1.ts.net:8446": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8088"}}}}}


def test_a_port_is_free_ours_or_taken():
    ports = tool.served(STATUS)
    demo = "http://127.0.0.1:8088"
    assert tool.judge(ports, 8447, demo)[0] == "free"
    assert tool.judge(ports, 8446, demo)[0] == "ours"
    verdict, text = tool.judge(ports, 8443, demo)
    assert verdict == "taken" and "http://127.0.0.1:4180" in text and text.endswith("free: 8445")
    assert tool.judge(ports, 8444, demo)[0] == "taken"     # the demo at / but another path beside it: not ours alone
    assert tool.judge(ports, 9000, demo)[0] == "taken"     # a plain TCP forward
    assert tool.name(STATUS) == "mac.tail1.ts.net" and tool.name({}) == ""

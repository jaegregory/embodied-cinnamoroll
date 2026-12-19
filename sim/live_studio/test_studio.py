"""Local tests. No paid calls, no user memory, no fixed port."""

import asyncio
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import numpy as np
import uvicorn
import websockets

import server
from butler import ACTIONS, Butler, Store


class Studio(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(Path(temp.name) / "memory.json")
        env = patch.dict(os.environ, {"LLM_API_KEY": ""})
        env.start()
        self.addCleanup(env.stop)

    def test_local(self):
        b = Butler(self.store)
        self.assertIn("买一个面包", b.respond("添加待办：买一个面包")["reply"])
        self.assertIn("15:30", b.respond("明天下午三点半提醒我开会")["reply"])
        b.respond("记住我喜欢红茶")
        b.respond("记住我喜欢红茶")
        restored = Butler(Store(self.store.path))
        self.assertIn("开会", restored.respond("查看日程")["reply"])
        self.assertEqual(restored.respond("我喜欢什么")["reply"].count("红茶"), 1)
        for text in ("提醒我开会", "今天29:00提醒我喝水", "不要提醒我喝水"):
            restored.respond(text)
        self.assertEqual(len(json.loads(self.store.path.read_text())["agenda"]), 2)
        self.assertEqual(
            {
                b.respond(t)["action"]
                for t in [
                    "不开心",
                    "害羞",
                    "抬头",
                    "歪头",
                    "拍耳",
                    "欢迎",
                    "开心",
                    "好奇",
                ]
            },
            set(ACTIONS),
        )
        self.store.path.write_text("{")
        self.assertIn("原文件", b.respond("添加待办：喝水")["reply"])
        self.assertEqual(self.store.path.read_text(), "{")

    def test_tools_over_http(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append((self.path, self.headers["Authorization"], data))
                calls = [
                    dict(
                        id=str(i),
                        type="function",
                        function=dict(name=name, arguments=json.dumps(args)),
                    )
                    for i, (name, args) in enumerate(
                        [
                            ("agenda", dict(operation="add", title="拿快递")),
                            ("memory", dict(operation="save", fact="喜欢茶")),
                            ("motion", dict(id="shy_peek")),
                        ]
                    )
                ]
                if len(seen) == 2:
                    self.send_error(503)
                    return
                response = dict(role="assistant", content=None, tool_calls=calls)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(
                    json.dumps({"choices": [{"message": response}]}).encode()
                )

        api = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(api.server_close)
        threading.Thread(target=api.serve_forever, daemon=True).start()
        self.addCleanup(api.shutdown)
        with patch.dict(
            os.environ,
            LLM_BASE_URL=f"http://127.0.0.1:{api.server_port}/v1",
            LLM_API_KEY="stub",
            LLM_MODEL="fake",
        ):
            b = Butler(self.store)
            reply = b.respond("添加待办拿快递，记住我喜欢茶，害羞地回应")
            self.assertEqual(reply["action"], "shy_peek")
            self.assertIn("拿快递", reply["reply"])
            self.assertEqual(len(seen), 2)
            self.assertEqual(seen[0][:2], ("/v1/chat/completions", "Bearer stub"))
            self.assertEqual(seen[0][2]["model"], "fake")
            self.assertEqual(len(seen[0][2]["tools"]), 3)
            self.assertEqual(
                [m["role"] for m in seen[1][2]["messages"]][-3:], ["tool"] * 3
            )
            self.assertEqual(len(json.loads(self.store.path.read_text())["agenda"]), 1)
            with patch.object(b, "completion", side_effect=OSError()):
                self.assertEqual(b.respond("拍耳")["mode"], "fallback")

    def test_r6_geometry_and_controls(self):
        s = server.SimSession()
        self.assertEqual(server.MODEL_XML.name, "r6_final.xml")
        self.assertEqual(len(server.CAD), 27)
        self.assertEqual(
            set(s.brain.primitive_lib) | set(server.GESTURES), set(ACTIONS)
        )
        peak = 0
        for action in ACTIONS:
            s.brain.trigger_event("play_primitive", dict(id=action))
            self.assertIsNotNone(s.brain.prim_traj)
            while s.brain.prim_traj is not None:
                frame = s.step_frame()
                L = frame["linkage"]
                for k in ("l", "r"):
                    horn = np.array(L["horn_" + k + "_tip"])
                    self.assertAlmostEqual(
                        np.linalg.norm(horn - L["horn_" + k + "_base"]),
                        0.020,
                        places=10,
                    )
                    self.assertAlmostEqual(
                        np.linalg.norm(horn - L["rod_" + k + "_top"]), 0.062, places=10
                    )
                self.assertTrue(np.isfinite(frame["telemetry"]["ear_l_tip_z_mm"]))
                peak = max(peak, frame["telemetry"]["residual_mm"])
        for ev in (
            "wake",
            "pat_head",
            "clap_left",
            "clap_right",
            "sleepy",
            "set_ab_mode",
            "set_plush_drag",
            "set_rl_comp",
            "gaze_target",
            "clear_target",
        ):
            s.brain.trigger_event(ev, dict(mode="shifted", enabled=True))
            for _ in range(30):
                frame = s.step_frame()
                peak = max(peak, frame["telemetry"]["residual_mm"])
        print("Max sampled residual mm", peak)
        self.assertLess(peak, 0.5)
        self.assertTrue(frame["telemetry"]["plush_drag_on"])
        self.assertEqual(frame["ab_mode"], "shifted")

    def test_web_vertices_match_mujoco(self):
        """Replay the browser transform and compare both vertex sets in a moving frame."""
        import trimesh
        from scipy.spatial import cKDTree
        from scipy.spatial.transform import Rotation

        session = server.SimSession()
        session.brain.trigger_event("play_primitive", {"id": "curious_double_tilt"})
        for _ in range(21):
            packet = session.step_frame()
        peak = 0.0
        for key, (path, body, offset) in server.CAD.items():
            pose = packet["r6"][body]
            rot = Rotation.from_quat([*pose[4:], pose[3]])
            original = trimesh.load(path, process=False).vertices
            displayed = rot.apply(original * 0.001 + offset) + pose[:3]
            geom = session.data.geom("vis_" + key[2:])
            mesh = session.model.mesh(key)
            start = int(mesh.vertadr[0])
            points = session.model.mesh_vert[start:start + int(mesh.vertnum[0])]
            compiled = points @ geom.xmat.reshape(3, 3).T + geom.xpos
            for a, b in [(displayed, compiled), (compiled, displayed)]:
                deviation = float(cKDTree(a).query(b)[0].max()) * 1000
                peak = max(peak, deviation)
                self.assertLess(deviation, 0.001, key)
        print("Maximum CAD / MuJoCo vertex difference (mm)", peak)

    def test_socket(self):
        with patch.object(server, "STORE", self.store), socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            host = "127.0.0.1:" + str(sock.getsockname()[1])
            api = uvicorn.Server(uvicorn.Config(server.app, log_level="error"))
            thread = threading.Thread(
                target=api.run, kwargs={"sockets": [sock]}, daemon=True
            )
            thread.start()
            try:
                for _ in range(200):
                    if api.started:
                        break
                    time.sleep(0.02)

                def get(path):
                    with urllib.request.urlopen(
                        "http://" + host + path, timeout=5
                    ) as r:
                        return r.read()

                self.assertEqual(json.loads(get("/api/health"))["mode"], "local")
                self.assertEqual(
                    len(json.loads(get("/api/primitives"))["primitives"]), 5
                )
                for p in json.loads(get("/api/r6/parts")):
                    self.assertGreater(len(get("/api/r6/mesh/" + p["id"])), 84)

                async def test():
                    async with websockets.connect(
                        "ws://" + host + "/ws", origin="http://" + host, proxy=None
                    ) as ws:

                        async def read():
                            return json.loads(await asyncio.wait_for(ws.recv(), 3))

                        self.assertIn("r6", await read())
                        await ws.send(
                            json.dumps({"type": "chat", "text": "一秒后提醒我喝水"})
                        )
                        seen = []
                        async with asyncio.timeout(7):
                            while len(seen) < 2:
                                packet = await read()
                                if packet.get("type") == "butler":
                                    seen.append(packet)
                                    frame = await read()
                                    self.assertEqual(
                                        frame["state"], "ANIME:" + packet["action"]
                                    )
                        self.assertIn("喝水", seen[1]["reply"])
                        self.assertTrue(seen[1]["reminder"])
                        await asyncio.sleep(0.15)
                        self.assertIsNone(self.store.pending())

                asyncio.run(test())
            finally:
                api.should_exit = True
                thread.join(timeout=4)


if __name__ == "__main__":
    unittest.main(verbosity=2)

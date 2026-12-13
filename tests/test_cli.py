import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

from tiger_audio import assets, cli, generate
from tiger_audio.runtime import PLANNER, Runtime


class Sandbox(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "assets"
        env = patch.dict(os.environ, TIGER_AUDIO_HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.output = self.root / "out.wav"

    def invoke(self, *args):
        out = io.StringIO()
        with patch("sys.argv", ["tiger-audio", *args, "--json"]), contextlib.redirect_stdout(out):
            code = cli.main()
        return code, json.loads(out.getvalue())


class Contracts(Sandbox):
    def test_optional_assets(self):
        rt = Runtime("supertonic")
        for v in cli.VOICES:
            keys = dict(rt.required(voice=v))
            self.assertEqual(
                [k for k in keys if k.startswith("voice_styles/")], [f"voice_styles/{v}.json"]
            )
        rt = Runtime("ace-step")
        self.assertEqual(set(dict(rt.required(vocal=True))) - set(dict(rt.required())), {PLANNER})
        self.assertFalse(dict(Runtime("earshot").required()))

    def test_invalid_before_install(self):
        empty = self.root / "empty.txt"
        empty.write_text(" \n")
        for args in [
            ("tts", "   "),
            ("tts", "대본", "--split"),
            ("tts", "a", "--voice", "F6"),
            ("tts", "a", "--lang", "xx"),
            ("tts", "--file", str(empty)),
            ("sfx", "page", "--sound", "page/turn"),
            ("music", "pop", "--duration", "7"),
            ("music", "pop", "--duration", "121"),
            ("music", "pop", "--duration", "30", "--lang", "en"),
            ("music", "pop", "--duration", "30", "--lyrics-file", str(empty)),
        ]:
            with self.subTest(args=args):
                code, data = self.invoke(*args, "-o", str(self.output))
                self.assertEqual((code, data["error"]["code"]), (2, 2))
        self.assertFalse(self.home.exists())
        self.assertFalse(self.output.exists())

    def test_doctor_read_only(self):
        with patch("tiger_audio.cli.supported", return_value=True):
            code, data = self.invoke("doctor")
        self.assertEqual(code, 0)
        self.assertTrue(all(e["status"] == "not_installed" for e in data["engines"].values()))
        self.assertFalse(self.home.exists())

    def test_existing_destination(self):
        self.output.write_bytes(b"original")
        code, _ = self.invoke("tts", "안녕", "-o", str(self.output))
        self.assertEqual(code, 2)
        self.assertEqual(self.output.read_bytes(), b"original")

    def test_split_one_session(self):
        args = cli.parser().parse_args(["tts", "첫째\n\n둘째. 셋째.", "--split", "-o", "clips"])
        with patch("tiger_audio.generate.run") as run:
            files, info = generate.speech(Runtime("supertonic"), args, self.root)
        run.assert_called_once()
        jobs = json.loads(run.call_args.kwargs["stdin"])["jobs"]
        self.assertEqual(jobs[1]["rows"], [[3, "둘째. 셋째."]])
        self.assertEqual([(p.name, i) for p, i in files], [("001.wav", 1), ("002.wav", 3)])
        self.assertEqual((info["voice"], info["lang"]), ("F2", "ko"))

    def test_planner_cannot_silently_fall_back(self):
        lyrics = self.root / "lyrics.txt"
        lyrics.write_text("바람이 불어")
        args = cli.parser().parse_args(
            [
                "music",
                "pop",
                "--duration",
                "30",
                "--lyrics-file",
                str(lyrics),
                "-o",
                str(self.output),
            ]
        )
        cli.validate(args)
        (self.root / "request0.json").write_text("{}")
        with patch("tiger_audio.generate.run") as run, self.assertRaises(assets.Failure):
            generate.music(Runtime("ace-step"), args, self.root)
        run.assert_called_once()
        self.assertEqual(
            json.loads((self.root / "request.json").read_text())["vocal_language"], "ko"
        )

    def test_earshot_incomplete_match(self):
        response = {"summary": "not followed: tail", "also": ["a", "b", "c", "d"]}
        args = cli.parser().parse_args(["sfx", "page", "-o", "out.wav"])
        with (
            patch("tiger_audio.generate.run", return_value=json.dumps(response)),
            self.assertRaises(assets.Failure) as error,
        ):
            generate.effect(Runtime("earshot"), args, self.root)
        self.assertEqual(error.exception.info["alternatives"], ["a", "b", "c"])

    def test_reject_silence_and_truncation(self):
        for raw in (bytes(8), b"\x01\x00" * 4):
            with wave.open(str(self.output), "wb") as w:
                w.setparams((1, 2, 44100, 0, "NONE", ""))
                w.writeframes(raw)
            if any(raw):
                self.assertEqual(generate.inspect_wav(self.output, "tts")["channels"], 1)
                self.output.write_bytes(self.output.read_bytes()[:-1])
            with self.assertRaises(ValueError):
                generate.inspect_wav(self.output, "tts")


class Response(io.BytesIO):
    def __init__(self, data, offset=None):
        super().__init__(data)
        self.status = 206 if offset is not None else 200
        self.headers = {"Content-Range": f"bytes {offset}-5/6"}


class Downloads(Sandbox):
    data = b"abcdef"
    asset = {
        "bytes": 6,
        "sha256": hashlib.sha256(data).hexdigest(),
        "url": "https://example.invalid/file",
    }

    def test_interrupted_then_resumed(self):
        with (
            patch("time.sleep") as sleep,
            patch(
                "urllib.request.urlopen", side_effect=[Response(b"abc"), Response(b"def", 3)]
            ) as open_url,
        ):
            assets.fetch(self.asset, self.output)
            assets.fetch(self.asset, self.output)
        self.assertEqual(open_url.call_count, 2)
        self.assertEqual(open_url.call_args.args[0].get_header("Range"), "bytes=3-")
        sleep.assert_called_once_with(1)
        self.assertEqual(self.output.read_bytes(), self.data)

    def test_range_ignored(self):
        with (
            patch("time.sleep"),
            patch("urllib.request.urlopen", side_effect=[Response(b"ab"), Response(self.data)]),
        ):
            assets.fetch(self.asset, self.output)
        self.assertEqual(self.output.read_bytes(), self.data)

    def test_bad_digest_not_committed(self):
        with (
            patch("time.sleep"),
            patch("urllib.request.urlopen", side_effect=lambda *a, **kw: Response(b"broken")),
            self.assertRaises(assets.Failure),
        ):
            assets.fetch(self.asset, self.output)
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.root.glob("*.part")))

    def test_copy_without_modifying_existing_files(self):
        original = self.root / "external"
        original.write_bytes(self.data)
        with patch("urllib.request.urlopen") as open_url:
            assets.fetch(self.asset, self.output, [original])
        open_url.assert_not_called()
        self.assertFalse(original.samefile(self.output))
        self.assertTrue(assets.valid(original, self.asset))

    def test_disk_space(self):
        with (
            patch("shutil.disk_usage") as disk,
            patch("urllib.request.urlopen") as open_url,
            self.assertRaises(assets.Failure),
        ):
            disk.return_value.free = 0
            assets.fetch(self.asset, self.output)
        open_url.assert_not_called()

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

from tiger_audio import assets, cli, generate, pulip, runtime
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


class Platforms(Sandbox):
    def test_linux_installation_and_diagnostics(self):
        with (
            patch("platform.system", return_value="Linux"),
            patch("platform.machine", return_value="x86_64"),
            patch("platform.libc_ver", return_value=("glibc", "2.28")),
        ):
            code, report = self.invoke("doctor")
            self.assertEqual(code, 0)
            for name, spec in runtime.ENGINES.items():
                rt = Runtime(name)
                self.assertEqual(report["engines"][name]["backend"], "cpu")
                self.assertEqual(set(spec["wheels"]), set(rt.spec["wheels"]))
                for pin, original in spec["wheels"].items():
                    wheel = rt.spec["wheels"][pin]
                    if original["url"].endswith("-any.whl"):
                        self.assertEqual(wheel, original)
                    else:
                        self.assertIn("manylinux", wheel["url"])
                        self.assertTrue(wheel["url"].endswith("x86_64.whl"))
                        self.assertRegex(wheel["sha256"], "^[0-9a-f]{64}$")
            self.assertFalse(self.home.exists())

    def test_unsupported_linux(self):
        with patch("platform.system", return_value="Linux"):
            for machine, libc in [
                ("aarch64", ("glibc", "2.39")),
                ("x86_64", ("glibc", "2.27")),
                ("x86_64", ("musl", "1.2")),
            ]:
                with (
                    patch("platform.machine", return_value=machine),
                    patch("platform.libc_ver", return_value=libc),
                ):
                    self.assertFalse(runtime.supported())
                    with self.assertRaises(assets.Failure):
                        Runtime("supertonic").prepare("F2")
            self.assertFalse(self.home.exists())

    def test_music_devices(self):
        lyrics = self.root / "lyrics.txt"
        lyrics.write_text("한 걸음 더", encoding="utf-8")
        for system, device, flag in [
            ("Linux", "CPU", "-DGGML_CPU=ON"),
            ("Darwin", "MTL0", "-DGGML_METAL=ON"),
        ]:
            with patch("platform.system", return_value=system):
                rt = Runtime("ace-step")
            self.assertIn(flag, rt.flags)
            self.assertEqual("-DCMAKE_SKIP_RPATH=ON" in rt.flags, system == "Linux")
            for vocal in (False, True):
                opts = ["--lyrics-file", str(lyrics)] if vocal else []
                args = cli.parser().parse_args(
                    ["music", "piano", "--duration", "8", "-o", str(self.output), *opts]
                )
                cli.validate(args)

                def plan(cmd, **kwargs):
                    if cmd[0].name == "ace-lm":
                        request = cmd[cmd.index("--request") + 1]
                        (self.root / "request0.json").write_bytes(request.read_bytes())

                with patch("tiger_audio.generate.run", side_effect=plan) as invoke:
                    generate.music(rt, args, self.root)
                commands = [call.args[0] for call in invoke.call_args_list]
                self.assertEqual(
                    [cmd[0].name for cmd in commands],
                    ["ace-lm", "ace-synth"] if vocal else ["ace-synth"],
                )
                for cmd in commands:
                    self.assertEqual(cmd[1:3], ["--device", device])
                    if cmd[0].name == "ace-lm" and device == "CPU":
                        self.assertEqual(cmd[-2:], ["--max-seq", "2048"])
                    else:
                        self.assertNotIn("--max-seq", cmd)

    def test_killed_process_reports_stage_and_recovery(self):
        with patch("subprocess.Popen") as popen:
            proc = popen.return_value.__enter__.return_value
            proc.communicate.return_value = ("", None)
            proc.returncode = -signal.SIGKILL
            with self.assertRaises(assets.Failure) as failure:
                runtime.run(["ace-lm"], stage="보컬 계획", code=4)
        self.assertEqual(failure.exception.code, 4)
        self.assertIn("보컬 계획", str(failure.exception))
        self.assertIn("메모리", failure.exception.info["hint"])

    def test_publish_exclusive(self):
        if not runtime.supported():
            self.skipTest("Requires a supported OS")
        for directory in (False, True):
            src = self.root / f"source-{directory}"
            dst = self.root / f"output-{directory}"
            if directory:
                src.mkdir()
                dst.mkdir()
            else:
                src.write_bytes(b"new")
                dst.write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                generate.publish(src, dst)
            self.assertTrue(src.exists())
            if not directory:
                self.assertEqual(dst.read_bytes(), b"existing")
            final = self.root / f"published-{directory}"
            generate.publish(src, final)
            self.assertTrue(final.exists())
            self.assertFalse(src.exists())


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
            ("tts", "a", "--style", "밝은 목소리"),
            ("tts", "a", "--seed", "1"),
            ("tts", "a", "--voice", "baram"),
            ("tts", "a", "--engine", "pulip", "--voice", "F2"),
            ("tts", "a", "--engine", "pulip", "--lang", "en"),
            ("tts", "a", "--engine", "pulip", "--style", "밝게"),
            ("tts", "a", "--engine", "pulip", "--speed", "1.4"),
            ("tts", "a", "--engine", "pulip", "--pitch", "-3.5"),
            ("tts", "a", "--engine", "pulip", "--pitch-range", "nan"),
            ("tts", "a", "--engine", "pulip", "--pause", "0"),
            ("tts", "a", "--speed", "1.1"),
            ("tts", "a", "--engine", "voxcpm2", "--style", "밝게", "--pitch", "0"),
            ("tts", "a", "--engine", "voxcpm2"),
            ("tts", "a", "--engine", "voxcpm2", "--style", "밝게", "--voice", "F2"),
            ("tts", "a", "--engine", "voxcpm2", "--style", "밝게", "--lang", "ko"),
            ("tts", "a", "--engine", "voxcpm2", "--style", "밝게)"),
            ("tts", "a", "--engine", "voxcpm2", "--style", "밝게", "--seed", "0"),
            ("tts", "a", "--engine", "voxcpm2", "--reference", str(empty)),
            ("sfx", "page", "--sound", "page/turn"),
            ("sfx", "page", "--n", "13"),
            ("sfx", "page", "--duration", "nan"),
            ("sfx", "--set", "film", "--no-loop"),
            ("sfx", "--set", "film", "--n", "1"),
            ("sfx", "--sound", "page/turn", "--loop"),
            ("music", "pop", "--duration", "0"),
            ("music", "pop", "--duration", "601"),
            ("music", "pop", "--duration", "30", "--lang", "en"),
            ("music", "pop", "--duration", "30", "--lyrics-file", str(empty)),
        ]:
            with self.subTest(args=args):
                with patch.object(Runtime, "prepare") as prepare:
                    code, data = self.invoke(*args, "-o", str(self.output))
                    prepare.assert_not_called()
                self.assertEqual((code, data["error"]["code"]), (2, 2))
        self.assertFalse(self.home.exists())
        self.assertFalse(self.output.exists())

    def test_music_accepts_both_duration_endpoints(self):
        for seconds in (1, 600):
            with self.subTest(seconds=seconds):
                args = cli.parser().parse_args(
                    ["music", "pop", "--duration", str(seconds), "-o", str(self.output)]
                )
                cli.validate(args)
                self.assertEqual(args.duration, seconds)

    def test_doctor_read_only(self):
        with patch("tiger_audio.cli.supported", return_value=True):
            code, data = self.invoke("doctor")
        self.assertEqual(code, 0)
        self.assertTrue(all(e["status"] == "not_installed" for e in data["engines"].values()))
        for name, engine in data["engines"].items():
            self.assertRegex(engine["checked_on"], r"^\d{4}-\d{2}-\d{2}$", name)
            self.assertTrue(runtime.ENGINES[name].get("held", {"reason": "x"})["reason"])
            self.assertEqual(engine["sources"][0]["revision"], engine["revision"])
        code, model = data["engines"]["pulip"]["sources"]
        self.assertEqual((code["kind"], code["path"]), ("git", "examples"))
        self.assertEqual((model["kind"], model["version"]), ("github-release", "1.0.0"))
        self.assertRegex("v1.1.0", model["tag"])
        acting = data["engines"]["voxcpm2"]["sources"]
        self.assertEqual(
            [source["kind"] for source in acting], ["git", "huggingface", "huggingface"]
        )
        self.assertTrue(all(source["quantized"]["bytes"] for source in acting[1:]))
        self.assertFalse(self.home.exists())

    def test_existing_destination(self):
        self.output.write_bytes(b"original")
        code, _ = self.invoke("tts", "안녕", "-o", str(self.output))
        self.assertEqual(code, 2)
        self.assertEqual(self.output.read_bytes(), b"original")

    def test_split_one_session(self):
        script = self.root / "script.txt"
        script.write_text("첫째\n\n둘째. 셋째.")
        args = cli.parser().parse_args(
            ["tts", "--file", str(script), "--split", "-o", str(self.root / "clips")]
        )
        cli.validate(args)
        with patch("tiger_audio.generate.run") as run:
            files, info = generate.speech(Runtime("supertonic"), args, self.root)
        run.assert_called_once()
        jobs = json.loads(run.call_args.kwargs["stdin"])["jobs"]
        self.assertEqual(jobs[1]["rows"], [[3, "둘째. 셋째."]])
        self.assertEqual(
            [(p.name, details["line"]) for p, details in files], [("001.wav", 1), ("002.wav", 3)]
        )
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

    def test_vocal_planner_codes_respect_only_the_synthesizer_limit(self):
        lyrics = self.root / "lyrics.txt"
        lyrics.write_text("바람이 불어", encoding="utf-8")
        plan = self.root / "request0.json"
        for seconds, count, kept in (
            (1, 106, 106),
            (30, 160, 160),
            (600, 3000, 3000),
            (600, 3101, 3000),
        ):
            with self.subTest(seconds=seconds, count=count):
                args = cli.parser().parse_args(
                    [
                        "music",
                        "folk",
                        "--duration",
                        str(seconds),
                        "--lyrics-file",
                        str(lyrics),
                        "-o",
                        str(self.output),
                    ]
                )
                cli.validate(args)
                codes = ["12"] * kept + ["34"] * (count - kept)

                def run(command, **kwargs):
                    if kwargs["stage"] == "보컬 계획":
                        request = json.loads((self.root / "request.json").read_text())
                        request["audio_codes"] = ",".join(codes)
                        plan.write_text(json.dumps(request))
                    else:
                        request = json.loads(plan.read_text())
                        self.assertEqual(request["duration"], seconds)
                        self.assertEqual(request["lyrics"], "바람이 불어")
                        self.assertEqual(len(request["audio_codes"].split(",")), kept)
                        self.assertEqual(request["audio_codes"], ",".join(codes[:kept]))

                with patch("tiger_audio.generate.run", side_effect=run):
                    _, result = generate.music(Runtime("ace-step"), args, self.root)
                self.assertEqual(result.get("planner_audio_codes_removed", 0), count - kept)

    def test_earshot_incomplete_match(self):
        response = {"summary": "not followed: tail", "also": ["a", "b", "c", "d"]}
        args = cli.parser().parse_args(["sfx", "page", "-o", "out.wav"])
        with (
            patch("tiger_audio.generate.run", return_value=json.dumps(response)),
            self.assertRaises(assets.Failure) as error,
        ):
            generate.effect(Runtime("earshot"), args, self.root)
        self.assertEqual(error.exception.info["alternatives"], ["a", "b", "c"])

    def test_effect_variants_are_verified_and_published_together(self):
        output = self.root / "effects"

        def render(command, *, cwd, **kwargs):
            self.assertIn("--n", command)
            self.assertIn("2", command)
            names = ["effect_1.wav", "effect_2.wav"]
            for name in names:
                with wave.open(str(cwd / name), "wb") as wav:
                    wav.setparams((1, 2, 48000, 0, "NONE", ""))
                    wav.writeframes(b"\x01\x00" * 48000)
            return json.dumps(
                {
                    "summary": "",
                    "sound": "page/turn",
                    "files": names,
                    "takes": [
                        {"file": name, "checks": {"ok": True}, "loop": False} for name in names
                    ],
                }
            )

        with (
            patch.object(Runtime, "prepare"),
            patch("tiger_audio.generate.run", side_effect=render),
        ):
            code, data = self.invoke("sfx", "--sound", "page/turn", "--n", "2", "-o", str(output))
            self.assertEqual(code, 0, data)
            self.assertEqual(
                [Path(row["path"]).name for row in data["files"]], ["effect_1.wav", "effect_2.wav"]
            )
            self.assertEqual(
                sorted(p.name for p in output.iterdir()), ["effect_1.wav", "effect_2.wav"]
            )

    def test_effect_rejects_a_conflicting_take_count_as_input_error(self):
        response = {"summary": "", "takes": [{"file": "effect_1.wav"}, {"file": "effect_2.wav"}]}
        with (
            patch.object(Runtime, "prepare"),
            patch("tiger_audio.generate.run", return_value=json.dumps(response)),
        ):
            code, data = self.invoke("sfx", "two variations of rain", "-o", str(self.output))
        self.assertEqual(code, 2, data)
        self.assertIn("--n", data["error"]["hint"])
        self.assertFalse(self.output.exists())

    def test_effect_returns_audit_warning_and_recovery_on_failure(self):
        response = {
            "summary": "",
            "files": ["effect.wav"],
            "sound": "rain/leaves",
            "takes": [
                {
                    "file": "effect.wav",
                    "checks": {
                        "ok": False,
                        "warnings": [{"code": "click", "msg": "audible click"}],
                    },
                }
            ],
        }

        def render(command, *, cwd, **kwargs):
            (cwd / "effect.wav").touch()
            return json.dumps(response)

        with (
            patch.object(Runtime, "prepare"),
            patch("tiger_audio.generate.run", side_effect=render),
        ):
            code, data = self.invoke("sfx", "--sound", "rain/leaves", "-o", str(self.output))
        self.assertEqual(code, 4, data)
        self.assertIn("audible click", data["error"]["message"])
        self.assertIn("효과음 ID", data["error"]["hint"])
        self.assertFalse(self.output.exists())

    def test_effect_rejects_unfulfilled_duration_and_loop(self):
        def render(command, *, cwd, **kwargs):
            self.assertEqual(command[-2:], ["--", "rain loop"])
            self.assertEqual(command[command.index("--dur") + 1], "2.0")
            with wave.open(str(cwd / "effect.wav"), "wb") as wav:
                wav.setparams((1, 2, 48000, 0, "NONE", ""))
                wav.writeframes(b"\x01\x00" * 48000)
            return json.dumps(
                {
                    "summary": "",
                    "sound": "weather/rain",
                    "files": ["effect.wav"],
                    "takes": [{"file": "effect.wav", "checks": {"ok": True}, "loop": loops}],
                }
            )

        with (
            patch.object(Runtime, "prepare"),
            patch("tiger_audio.generate.run", side_effect=render),
        ):
            for loops in (False, True):
                code, data = self.invoke(
                    "sfx", "rain", "--loop", "--duration", "2", "-o", str(self.output)
                )
                self.assertEqual(code, 2, data)
                if loops:
                    self.assertIn("2초", data["error"]["message"])
                    self.assertIn("1.000초", data["error"]["message"])
                else:
                    self.assertIn("반복", data["error"]["message"])
                self.assertFalse(self.output.exists())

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

    def test_music_rejects_large_dc_offset_per_channel(self):
        for left, right in [(25773, 11931), (12000, -12000), (0, -20000), (0, 0)]:
            with wave.open(str(self.output), "wb") as wav:
                wav.setparams((2, 2, 48000, 0, "NONE", ""))
                wav.writeframes(
                    struct.pack("<hhhh", left + 50, right + 50, left - 50, right - 50) * 40000
                )
            if left or right:
                with self.assertRaises(assets.Failure) as failed:
                    generate.inspect_wav(self.output, "music")
                self.assertEqual(failed.exception.code, 4)
                self.assertIn("--seed", failed.exception.info["hint"])
            else:
                self.assertEqual(generate.inspect_wav(self.output, "music")["channels"], 2)


class GameSpeech(Sandbox):
    def test_respelling_is_reported(self):
        args = cli.parser().parse_args(
            ["tts", "안녕 tiger", "--engine", "pulip", "--pitch", "-3", "-o", str(self.output)]
        )
        cli.validate(args)
        with patch("tiger_audio.generate.run", return_value='["tiger"]\n') as run:
            files, info = generate.game_speech(Runtime("pulip"), args, self.root)
        request = json.loads(run.call_args.kwargs["stdin"])
        self.assertEqual((request["voice"], len(files)), ("baram", 1))
        tuning = {"speed": 1.0, "pitch": -3.0, "pitch_range": 1.0, "pause": 0.22}
        self.assertEqual(request["tuning"], tuning)
        self.assertEqual({name: info[name] for name in tuning}, tuning)
        self.assertEqual(info["respell"], ["tiger"])

    def test_numbers_before_counters(self):
        g2p = SimpleNamespace(_number=lambda number: f"<{number}>")
        for text, expected in [
            ("100명", "<100>명"),
            ("1,500 명", "<1,500> 명"),
            ("2.5개", "<2.5>개"),
            ("5개월", "<5>개월"),
            ("10달러", "<10>달러"),
            ("3명과 24시간", "3명과 24시간"),
            ("100원", "100원"),
            ("10:30시", "10:30시"),
        ]:
            self.assertEqual(pulip.counted(text, g2p), expected)

    def test_only_unknown_words_are_collected(self):
        letters = {"A": "에이", "B": "비", "H": "에이치", "I": "아이"}
        g2p = SimpleNamespace(
            LETTER_KO=letters,
            _english=lambda word: (
                "하이" if word == "hi" else "".join(letters.get(c, "") for c in word.upper())
            ),
        )
        found = []
        pulip.watch_words(g2p, found)
        for word in ("hi", "AI", "v", "aba", "H100"):
            g2p._english(word)
        self.assertEqual(found, ["aba", "H100"])


class ActedSpeech(Sandbox):
    def wav(self, path, seconds=1, rate=48000, channels=1):
        with wave.open(str(path), "wb") as out:
            out.setparams((channels, 2, rate, 0, "NONE", ""))
            out.writeframes(b"\x01\x02" * channels * round(rate * seconds))
        return path

    def speak(self, *options, seconds=1, text="첫 문장입니다.\n둘째 문장입니다."):
        script = self.root / "script.txt"
        script.write_text(text)
        args = cli.parser().parse_args(
            ["tts", "--file", str(script), "--engine", "voxcpm2", *options, "-o", str(self.output)]
        )
        cli.validate(args)
        calls = []

        def run(command, **_):
            command = list(map(str, command))
            calls.append(command)
            self.wav(command[command.index("-o") + 1], seconds)

        with patch("tiger_audio.generate.run", run):
            outputs, info = generate.acted_speech(Runtime("voxcpm2"), args, self.root)
        return calls, outputs, info

    def test_described_voice_is_kept_for_every_line(self):
        calls, outputs, info = self.speak("--style", "지친 남성", "--seed", "7")
        first, second = calls
        self.assertIn("(지친 남성)첫 문장입니다.", first)
        self.assertNotIn("-r", first)
        self.assertIn("둘째 문장입니다.", second)
        self.assertEqual(second[second.index("-r") + 1], first[first.index("-o") + 1])
        self.assertEqual((info["seed"], info["style"]), (7, "지친 남성"))
        metadata = generate.inspect_wav(outputs[0][0], "tts", rate=48000)
        self.assertAlmostEqual(metadata["duration_seconds"], 2.3)
        self.assertFalse(list(self.root.glob(".voice-*")))

    def test_reference_keeps_direction_on_every_line(self):
        reference = self.wav(self.root / "voice.wav", rate=44100, channels=2)
        calls, _, info = self.speak("--reference", str(reference), "--style", "다급하게")
        self.assertTrue(all("-r" in call for call in calls))
        self.assertTrue(all(any(a.startswith("(다급하게)") for a in call) for call in calls))
        self.assertEqual(info["reference"], str(reference))
        self.assertTrue(1 <= info["seed"] < 2**31)

    def test_unfinished_speech_is_rejected(self):
        with self.assertRaises(assets.Failure) as failed:
            self.speak("--style", "밝게", text="짧다.", seconds=32)
        self.assertEqual(failed.exception.code, 4)
        self.assertIn("--seed", failed.exception.info["hint"])

    def test_phrases_keep_all_text(self):
        text = "가나다. " * 40 + "마" * 130 + " 끝"
        parts = list(generate.phrases(text))
        self.assertTrue(all(0 < len(part) <= 120 for part in parts))
        self.assertEqual("".join(parts).replace(" ", ""), text.replace(" ", ""))
        japanese = "今日は会議が三つもありました。" * 12
        self.assertTrue(all(part.endswith("。") for part in generate.phrases(japanese)))
        self.assertEqual(list(generate.phrases("本当！？")), ["本当！？"])

    def test_truncated_reference_stops_before_installing(self):
        reference = self.wav(self.root / "voice.wav", rate=44100)
        reference.write_bytes(reference.read_bytes()[:-1001])
        with patch.object(Runtime, "prepare") as prepare:
            code, data = self.invoke(
                *("tts", "안녕", "--engine", "voxcpm2", "--reference", str(reference)),
                *("-o", str(self.output)),
            )
        self.assertEqual(code, 2)
        self.assertIn("잘려", data["error"]["message"])
        prepare.assert_not_called()

    def test_memory_shortage_stops_and_offers_supertonic_only_when_it_fits(self):
        for free, offered in [(2_000_000_000, True), (300_000_000, False)]:
            with (
                self.subTest(free=free),
                patch("tiger_audio.runtime.available_memory", return_value=free),
                patch.object(Runtime, "prepare") as prepare,
            ):
                code, data = self.invoke(
                    *("tts", "안녕", "--engine", "voxcpm2", "--style", "밝게"),
                    *("-o", str(self.output)),
                )
                prepare.assert_not_called()
                self.assertEqual(code, 3)
                self.assertIn("3.5 GB", data["error"]["message"])
                self.assertEqual("alternatives" in data["error"], offered)
                self.assertEqual("Supertonic" in data["error"]["hint"], offered)
        self.assertFalse(self.home.exists())

    def test_notes_do_not_change_an_installed_runtime(self):
        before = Runtime("voxcpm2").path
        spec = runtime.ENGINES["voxcpm2"] | {"checked_on": "2099-01-01", "held": {}}
        with patch.dict(runtime.ENGINES, voxcpm2=spec):
            self.assertEqual(Runtime("voxcpm2").path, before)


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

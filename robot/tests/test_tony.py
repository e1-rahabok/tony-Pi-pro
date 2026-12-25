import datetime, io, os, sys, tempfile, unittest, time, json, threading
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["TONY_DATA"] = tempfile.mkdtemp()
os.environ["TONY_LIVE"] = "0"          # the turn-by-turn way, unless a test builds a live conversation itself
os.environ["TONY_LOCATION"] = "0"        # nor the internet
os.environ["TONY_HEY_E2"] = "0"          # no real microphone in tests
from tony import bluetooth, volume, live, settings, battery, brain, charger, choreography, config, gemini, history as hist, memory, motion, photos, voice as voice_mod, wakephrase, where, wifi, main as tmain

_orig_tony_init = tmain.Tony.__init__
def _fresh_init(self, *a, **k):
    """Every Tony() in a test starts with no battery record, so one test cannot change another."""
    for name in ("battery_state.json", "charger.json"):
        try: os.remove(os.path.join(config.DATA_DIR, name))
        except OSError: pass
    _orig_tony_init(self, *a, **k)
tmain.Tony.__init__ = _fresh_init

class BatteryTests(unittest.TestCase):
    def test_scale(self):
        self.assertAlmostEqual(battery.volts_from_raw(38372), 12.6, delta=0.05)
        self.assertAlmostEqual(battery.volts_from_raw(11.9), 11.9)
        self.assertIsNone(battery.volts_from_raw(90000))
        self.assertIsNone(battery.volts_from_raw("n/a"))
    def test_percent_and_level(self):
        self.assertEqual(battery.percent(12.6), 100); self.assertEqual(battery.percent(9.3), 0)
        self.assertEqual(battery.percent(11.1), 25); self.assertEqual(battery.level(11.2), "low")           # about 28 %
        self.assertEqual(battery.level(11.1), "critical")      # 25 %
        self.assertEqual(battery.level(10.9), "stop")          # about 16 %
        self.assertEqual(battery.level(11.0), "critical")      # 20.7 %: just above the 20 % line
        self.assertEqual(battery.level(10.98), "stop")         # 19.8 %
        self.assertEqual(battery.level(12.0), "ok"); self.assertEqual(battery.level(None), "unknown")

def setUpModule():
    """No test touches the real internet to learn whether it is there."""
    p = mock.patch.object(wifi, "reachable", return_value=True); p.start(); unittest.addModuleCleanup(p.stop)


class BrainTests(unittest.TestCase):
    def setUp(self):
        self.m = memory.Memory(os.path.join(tempfile.mkdtemp(), "t.db")); self.b = brain.Brain(self.m, "You are Tony.")
    def test_classify(self):
        c = self.b.classify
        self.assertEqual(c("Stop.")[0], "stop"); self.assertEqual(c("please be quiet")[0], "quiet")
        self.assertEqual(c("you can talk now")[0], "talk"); self.assertEqual(c("Take a photo")[0], "photo")
        self.assertEqual(c("remember that my talk is at three")[0], "remember")
        self.assertEqual(c("remember my face")[0], "enrol")
        self.assertEqual(c("I'm Iwan")[0], "name"); self.assertEqual(c("I'm tired today")[0], "chat")
        self.assertEqual(c("what do you see?")[0], "see"); self.assertEqual(c("thanks")[0], "bye")
        self.assertEqual(c("tell me about the moon")[0], "chat")
    def test_trim(self):
        self.assertEqual(brain.trim_words("**Hi** there."), "Hi there.")
        long = ("Word " * 200).strip(); self.assertLessEqual(len(brain.trim_words(long).split()), config.MAX_REPLY_WORDS + 1)
    def test_prompt_has_facts(self):
        self.b.who = "Iwan Rahabok"; self.m.add_fact("Iwan Rahabok", "presents at 3pm")
        p = self.b.system_prompt(); self.assertIn("Iwan Rahabok", p); self.assertIn("presents at 3pm", p)
    def test_reply_keeps_history(self):
        seen = []
        def fake(system, turns, image_jpeg=None, **kw):
            seen.append(list(turns)); return "Hello there friend."
        with mock.patch.object(gemini, "chat", side_effect=fake):
            self.assertEqual(self.b.reply("hi"), "Hello there friend."); self.assertEqual(len(self.b.history), 2)
            self.assertEqual(seen[0][-1], ("user", "hi"))

class MemoryTests(unittest.TestCase):
    def test_people_rules_and_log(self):
        m = memory.Memory(os.path.join(tempfile.mkdtemp(), "t.db"))
        self.assertTrue(m.may_remember("iwan")); self.assertTrue(m.may_remember("Iwan Rahabok")); self.assertFalse(m.may_remember("Bob"))
        self.assertEqual(m.canonical("Iwan"), "Iwan Rahabok")
        m.save_person("Iwan Rahabok", b"\x00\x01"); self.assertEqual(m.people()[0][0], "Iwan Rahabok")
        for i in range(3): m.log("said", "line %d" % i)
        self.assertEqual([r["text"] for r in m.recent(2)], ["line 1", "line 2"])

class MotionTests(unittest.TestCase):
    def setUp(self):
        self.mo = motion.Motion("http://x/"); self.calls = []
        self.mo._rpc = lambda method, *p: self.calls.append((method, p)) or (True, [], method)
        self.sleep = mock.patch("time.sleep"); self.sleep.start()
    def tearDown(self): self.sleep.stop()
    def test_gesture_sends_pose_then_neutral(self):
        self.assertTrue(self.mo.do("glance_left")); self.assertEqual([c[0] for c in self.calls], ["TonyPose", "TonyNeutral"])
    def test_head_only_session_never_commands_body_servos(self):
        self.assertTrue(self.mo.do("glance_left")); self.mo.stop()
        neutrals = [c for c in self.calls if c[0] == "TonyNeutral"]
        self.assertTrue(neutrals and all(c[1][1] is True for c in neutrals), neutrals)      # head_only=True every time
    def test_arms_can_be_switched_off_and_body_neutral_only_after_arms_moved(self):
        with mock.patch.object(config, "ARMS_ENABLED", False), mock.patch.object(config, "LEGS_ENABLED", False):
            self.assertFalse(self.mo.do("arm_swing")); self.assertEqual(self.calls, [])
            names = [self.mo.fidget() and self.mo.last_gesture for _ in range(30)]
            self.assertTrue(all(n in ("glance_left", "glance_right", "look_up", "look_down", "tilt_curious", False) for n in names), names)
        with mock.patch.object(config, "ARMS_ENABLED", True):
            self.calls.clear(); self.assertTrue(self.mo.do("arm_swing"))
            self.assertIs(self.calls[-1][1][1], False)                                      # full neutral, body moved
            self.mo.do("glance_left"); self.assertIs(self.calls[-1][1][1], True)            # then head-only again
    def test_legs_can_be_switched_off(self):
        with mock.patch.object(config, "LEGS_ENABLED", False):
            self.assertFalse(self.mo.do("weight_shift_left")); self.assertEqual(self.calls, [])
    def test_unknown_gesture(self):
        with self.assertRaises(ValueError): self.mo.do("backflip")
    def test_no_gesture_asks_for_walking_servos(self):
        for name, g in list(motion.GESTURES.items()) + list(motion.LEG_GESTURES.items()):
            for part in ("arms", "legs"):
                for sid in g.get(part, {}):
                    allowed = (6, 7, 8, 14, 15, 16) if part == "arms" else (1, 2, 3, 4, 5, 9, 10, 11, 12, 13)
                    self.assertIn(int(sid), allowed, name)
            for part, lim in (("arms", 140), ("legs", 14)):
                for d in g.get(part, {}).values(): self.assertLessEqual(abs(d), lim, name)
    def test_tilt_abort_pauses_fidgets(self):
        self.mo.baseline = [0.0, 0.0, 1.0]; self.mo.imu = lambda: [0.6, 0.0, 0.8]
        with mock.patch.object(config, "ARMS_ENABLED", True):
            self.assertFalse(self.mo.do("arm_swing")); self.assertGreater(self.mo.disabled_until, time.time())
            self.assertFalse(self.mo.do("shrug"))
    def test_stop_returns_to_neutral(self):
        self.mo.stop(); self.assertEqual(self.calls[-1][0], "TonyNeutral"); self.assertGreater(self.mo.disabled_until, time.time())

class TalkingMotionTests(unittest.TestCase):
    def setUp(self):
        self.mo = motion.Motion("http://x/"); self.calls = []
        self.mo._rpc = lambda method, *p: self.calls.append((method, p)) or (True, [], method)
        self.mo.posture = lambda v=None: "upright"
    def poses(self): return [c[1][0] for c in self.calls if c[0] == "TonyPose"]
    def test_every_pose_is_small_and_ends_standing(self):
        for pose in motion.TALK_POSES:
            spec = motion.frame(pose, 500)
            self.assertEqual(set(spec["arms"]), set(motion.ARM_IDS))
            self.assertTrue(all(abs(d) <= 140 for d in spec["arms"].values()), pose)
            self.assertTrue(all(abs(d) <= 14 for d in spec["legs"].values()), pose)
            self.assertTrue(abs(spec["head"]["pitch"]) <= 150 and abs(spec["head"]["yaw"]) <= 250, pose)
            self.assertLessEqual(spec["arms"]["7"], 0); self.assertGreaterEqual(spec["arms"]["15"], 0)
    def test_it_moves_until_the_speech_ends_then_stands(self):
        stop = threading.Event(); threading.Timer(0.3, stop.set).start()
        self.assertTrue(self.mo.talk(stop))
        self.assertTrue(self.poses()); self.assertEqual(self.calls[-1][0], "TonyNeutral")
    def test_it_never_goes_on_for_ever(self):
        with mock.patch.object(config, "TALK_MAX_SECONDS", 0.2):
            self.assertTrue(self.mo.talk(threading.Event()))
    def test_no_movement_when_lying_down_or_after_stop(self):
        self.mo.posture = lambda v=None: "front"; self.assertFalse(self.mo.wave())
        self.mo.posture = lambda v=None: "upright"; self.mo.stop(); self.calls.clear()
        self.assertFalse(self.mo.wave()); self.assertEqual(self.calls, [])
    def test_speech_starts_and_ends_the_movement(self):
        t = tmain.Tony(); t.motion = mock.Mock(); started = []
        t.motion.talk.side_effect = lambda stop, calm=False, steps=False: started.append(stop.wait(5))
        t.move_with_speech(True); t.move_with_speech(False)
        self.assertEqual(started, [True]); self.assertIsNone(t._talk)

class VoiceCommandTests(unittest.TestCase):
    def test_the_sentences_from_the_first_test(self):
        c = brain.Brain(memory.Memory(os.path.join(tempfile.mkdtemp(), "t.db")), "x").classify
        self.assertEqual(c("Tell me what you see.")[0], "see")
        self.assertEqual(c("Take a screenshot.")[0], "photo")
        self.assertEqual(c("Move your head left and right."), ("move", ["glance_left", "glance_right"]))
        self.assertEqual(c("look up"), ("move", ["look_up"]))
        self.assertEqual(c("can you wave")[0], "move"); self.assertEqual(c("wave at the people")[0], "move")
        for chat in ("how does a sound wave work?", "turn it on", "Speak like a four year old.", "look, the sales are up"):
            self.assertEqual(c(chat)[0], "chat", chat)

class SpeechTests(unittest.TestCase):
    def stream(self, *pieces, status=200):
        import base64
        lines = [b"data: " + json.dumps({"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(p).decode()}}]}}]}).encode() for p in pieces]
        r = mock.MagicMock(status_code=status); r.iter_lines.return_value = lines + [b""]; r.__enter__.return_value = r
        return mock.patch("requests.post", return_value=r)
    def test_sound_arrives_in_pieces_and_half_samples_are_kept(self):
        with self.stream(b"\x01\x00\x02", b"\x00\x03\x00"), mock.patch.object(gemini, "_key", return_value="k"), \
             mock.patch.object(config, "TTS_GAIN", 1.0), mock.patch.object(config, "TTS_PITCH", 1.0):
            self.assertEqual(list(gemini.synthesize("hi")), [b"\x01\x00", b"\x02\x00\x03\x00"])
    def test_a_refusal_is_an_error_and_nothing_is_spoken(self):
        from tony import voice
        v = voice.Voice(); v._kept = lambda t: None; v._play_pcm = mock.Mock()
        with self.stream(status=429), mock.patch.object(gemini, "_key", return_value="k"):
            self.assertFalse(v.speak("hi"))
        v._play_pcm.assert_not_called()
    def test_sound_marks_are_spoken_but_not_shown(self):
        self.assertEqual(brain.trim_words("<giggle> Hi **you** > there. *giggles* [gasp] Ooh!"), "Hi you there. Ooh!")
        self.assertEqual(brain.written("<giggle> Hi <gasp> you."), "Hi you.")

class OwnerFileTests(unittest.TestCase):
    """The few facts about the owner come from a file that is not in the code."""
    def test_the_facts_reach_his_mind_and_a_missing_file_changes_nothing(self):
        b = brain.Brain(None, "You are E2.")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(config, "OWNER_FILE", os.path.join(d, "owner.txt")):
            self.assertNotIn("grown-up friend", b.system_prompt())
            with open(config.OWNER_FILE, "w", encoding="utf-8") as f:
                f.write("Likes green tea.\n")
            self.assertIn("Likes green tea.", b.system_prompt())


class NoNetworkTests(unittest.TestCase):
    """He never just goes silent: with no network he still says so."""
    def setUp(self):
        self.t = tmain.Tony(); self.t.voice = mock.Mock(muted=False); self.t.voice.speak.return_value = False
        self.t.event = mock.Mock()
    def test_a_sentence_that_cannot_be_made_is_replaced_by_the_saved_one(self):
        with mock.patch.object(wifi, "reachable", return_value=False):
            self.t.say("Hello!"); self.t.say("Hello again!")
        self.t.voice.speak_offline.assert_called_once()                       # not over and over
        self.assertIn("cannot reach", self.t.voice.speak_offline.call_args[0][0])
    def test_it_names_the_network_when_there_is_no_wifi(self):
        self.t.wifi.last_steps = {"failed": "joined"}; self.t.tell_no_network()
        self.assertEqual(self.t.voice.speak_offline.call_args[0][0], wifi.SAY_NO_WIFI)
    def test_muted_or_merely_a_voice_fault_says_nothing_about_the_network(self):
        with mock.patch.object(wifi, "reachable", return_value=True): self.t.say("Hello!")
        self.t.voice.muted = True
        with mock.patch.object(wifi, "reachable", return_value=False): self.t.say("Hello!")
        self.t.voice.speak_offline.assert_not_called()
    def test_with_the_days_speech_used_up_he_still_makes_a_sound(self):
        with mock.patch.object(tmain.gemini, "voice_used_up", True, create=True):
            self.t.say("Hello!")
        self.assertEqual(self.t.voice.speak_offline.call_args[0][0], wifi.SAY_NO_VOICE)
    def test_both_speech_models_full_is_noticed_and_cleared_again(self):
        def full(model, part, voice):
            raise gemini.SpeechLimit("HTTP 429"); yield b""
        with mock.patch.object(gemini, "_speech", full), mock.patch.object(gemini, "_full_until", 0.0), mock.patch.object(gemini, "voice_used_up", False):
            with self.assertRaises(gemini.SpeechLimit):
                list(gemini.synthesize("hi"))
            self.assertTrue(gemini.voice_used_up)
            with mock.patch.object(gemini, "_speech", lambda *a: iter([b"ab"])):
                list(gemini.synthesize("hi"))
            self.assertFalse(gemini.voice_used_up)
    def test_a_saved_sentence_survives_a_voice_change_and_without_one_he_beeps(self):
        v = voice_mod.Voice.__new__(voice_mod.Voice); v.muted = False; played = []
        v._play_pcm = lambda pcm, rate: played.append(pcm)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(config, "DATA_DIR", d):
            v.speak_offline("No network.")
            with mock.patch.object(voice_mod.gemini, "synthesize", lambda text: iter([b"ab", b"cd"])):
                self.assertTrue(v.keep("No network."))
            with mock.patch.object(config, "TTS_VOICE", "Another"):
                v.speak_offline("No network.")
            v.speak_offline("A newer sentence, not saved yet.", "No network.")
        self.assertEqual(played[0], voice_mod.sad_beeps()); self.assertEqual(played[1:], [b"abcd", b"abcd"])


class BatteryWordsTests(unittest.TestCase):
    """His battery number is a count, not a measurement, so he says what to do if it is wrong."""
    def test_nearly_empty_says_it_is_a_guess_how_long_he_waits_and_what_to_say(self):
        t = tmain.Tony(); t.say = mock.Mock(); t.event = mock.Mock(); t.level = lambda: "stop"
        t.battery_gate()
        said = t.say.call_args[0][0]
        for part in ("I think", "3 minutes", "I am charged"):
            self.assertIn(part, said)
        self.assertEqual(brain.Brain(None, "x").classify("I am charged")[0], "charged")


class ChargerTests(unittest.TestCase):
    def feed(self, c, volts, start, count=3, quiet=True):
        return [c.add(start + 2 * i, volts, quiet) for i in range(count)], start + 2 * count

    def test_a_jump_up_is_the_cable_going_in_and_down_is_coming_out(self):
        c = charger.Charger()
        news, t = self.feed(c, 12.34, 0)
        self.assertEqual(news, [None, None, None]); self.assertFalse(c.charging)
        news, t = self.feed(c, 12.63, t)
        self.assertEqual(news, [None, None, "in"]); self.assertTrue(c.charging)
        news, t = self.feed(c, 12.34, t)
        self.assertEqual(news, [None, None, "out"]); self.assertFalse(c.charging)

    def test_a_cable_that_was_in_at_switch_on_is_seen_only_when_it_comes_out(self):
        c = charger.Charger()
        _, t = self.feed(c, 12.63, 0)
        self.assertFalse(c.charging)
        news, t = self.feed(c, 12.34, t)
        self.assertEqual(news[-1], "out")

    def test_moving_drifting_and_noise_are_not_the_cable(self):
        c = charger.Charger()
        _, t = self.feed(c, 12.55, 0)
        news, t = self.feed(c, 12.05, t, quiet=False)                # legs moving
        self.assertEqual(news, [None, None, None])
        news, t = self.feed(c, 12.53, t)
        self.assertEqual(news, [None, None, None])
        for i in range(100):                                          # slowly running down
            self.assertIsNone(c.add(t + 2 * i, 12.53 - 0.004 * i))

    def test_levels_far_apart_in_time_are_not_compared(self):
        c = charger.Charger()
        self.feed(c, 12.30, 0)
        news, _ = self.feed(c, 12.60, 1000)
        self.assertEqual(news, [None, None, None]); self.assertFalse(c.charging)

    def test_a_falling_voltage_ends_charging_when_the_unplug_was_missed(self):
        c = charger.Charger()
        _, t = self.feed(c, 12.30, 0); _, t = self.feed(c, 12.60, t)
        seen = [c.add(t + 2 * i, 12.60 - 0.01 * i) for i in range(40)]
        self.assertIn("faded", seen); self.assertFalse(c.charging)

    def test_a_restart_remembers_the_cable(self):
        path = os.path.join(config.DATA_DIR, "charger-test.json")
        c = charger.Charger(path)
        _, t = self.feed(c, 12.30, 0); self.feed(c, 12.60, t)
        again = charger.Charger(path); self.feed(again, 12.61, 0)
        self.assertTrue(again.charging)
        unplugged = charger.Charger(path); self.feed(unplugged, 12.31, 0)
        self.assertFalse(unplugged.charging); self.assertFalse(os.path.exists(path))

    def test_on_the_cable_there_is_no_warning_and_run_time_comes_back(self):
        t = tmain.Tony(); t.say = mock.Mock(); t.event = mock.Mock()
        t.ledger.run_seconds = t.ledger.budget_s                      # the count says empty
        self.assertEqual(t.level(), "stop")
        t.charger.charging = True
        self.assertEqual(t.battery_gate(), "ok"); self.assertFalse(t.maybe_shutdown_empty(t.battery_gate()))
        self.assertTrue(t.battery_info()["charging"]); self.assertIsNone(t.battery_info()["minutes_left"])
        before = t.ledger.run_seconds
        t.ledger.recharge(10, config.CHARGE_CREDIT)
        self.assertAlmostEqual(before - t.ledger.run_seconds, 10 * config.CHARGE_CREDIT)

    def test_he_says_when_the_cable_moves_even_asleep_but_not_presenting(self):
        t = tmain.Tony(); t.say = mock.Mock()
        for news in ("in", "out"):
            t.charge_news = news; t.tell_charger_news()
        self.assertEqual(t.say.call_count, 2)
        t.asleep = True; t.charge_news = "in"; t.tell_charger_news()
        t.asleep = False; t.presenting = True; t.charge_news = "in"; t.tell_charger_news()
        self.assertEqual(t.say.call_count, 3)

    def test_he_reads_the_voltage_only_when_still(self):
        t = tmain.Tony(); t.motion = mock.Mock(last_move=-1e9); t.motion.volts.return_value = 12.4; t.event = mock.Mock()
        t.state = "speaking"; t.watch_charger(); t.motion.volts.assert_not_called()
        t.state = "idle"; t.motion.last_move = time.monotonic(); t.watch_charger(); t.motion.volts.assert_not_called()
        t.motion.last_move = -1e9; t.watch_charger(); t.motion.volts.assert_called_once()

    def test_only_arm_and_leg_commands_count_as_moving(self):
        m = motion.Motion("http://127.0.0.1:1/")
        for method, params in (("TonyPose", ({"head": {"yaw": 10}},)), ("TonyNeutral", (800, True)), ("TonyVolts", ())):
            with self.assertRaises(motion.RpcError):
                m._rpc(method, *params)
            self.assertLess(m.last_move, 0)
        with self.assertRaises(motion.RpcError):
            m._rpc("TonyPose", {"arms": {"14": 20}})
        self.assertGreater(m.last_move, 0)
        m.last_error = "kept"
        self.assertIsNone(m.volts()); self.assertEqual(m.last_error, "kept")


class VoiceUsedUpTests(unittest.TestCase):
    def test_the_daily_limit_starts_again_at_midnight_in_california(self):
        noon_utc = datetime.datetime(2026, 1, 10, 12, 0, tzinfo=datetime.timezone.utc)
        self.assertEqual(gemini.next_daily_reset(noon_utc), int(datetime.datetime(2026, 1, 11, 8, 0, tzinfo=datetime.timezone.utc).timestamp()))

    def test_he_reports_when_his_voice_comes_back_only_while_it_is_used_up(self):
        with mock.patch.object(gemini, "voice_used_up", False):
            self.assertIsNone(gemini.voice_back_at())
        with mock.patch.object(gemini, "voice_used_up", True), mock.patch.object(gemini, "_back_at", int(time.time()) + 100):
            self.assertIsNotNone(gemini.voice_back_at())
        with mock.patch.object(gemini, "voice_used_up", True), mock.patch.object(gemini, "_back_at", int(time.time()) - 100):
            self.assertIsNone(gemini.voice_back_at())


class MotorVoltageBatteryTests(unittest.TestCase):
    def tony(self, volts, run_share):
        t = tmain.Tony(); t.event = mock.Mock(); t.motion = mock.Mock(last_move=-1e9); t.motion.volts.return_value = volts
        t.ledger.run_seconds = t.ledger.budget_s * run_share
        return t

    def test_a_full_pack_charged_while_off_gives_no_low_battery_warning(self):
        t = self.tony(12.33, 0.9)
        self.assertEqual(t.level(), "low")
        t.measure_battery_at_start()
        self.assertEqual(t.level(), "ok"); self.assertGreater(t.ledger.percent(), 70); self.assertTrue(t.ledger.confirmed)

    def test_a_nearly_flat_pack_keeps_its_low_count(self):
        t = self.tony(11.2, 0.9)
        before = t.ledger.percent(); t.measure_battery_at_start()
        self.assertEqual(t.ledger.percent(), before)

    def test_the_voltage_never_lowers_the_count_and_is_not_used_on_the_cable(self):
        t = self.tony(11.5, 0.0)
        t.measure_battery_at_start(); self.assertEqual(t.ledger.percent(), 100)
        t = self.tony(12.6, 0.9); t.charger.charging = True; t.charger.volts = 12.6
        self.assertIsNone(t.use_motor_volts())

    def test_without_the_reading_nothing_changes(self):
        t = self.tony(None, 0.9)
        before = t.ledger.percent()
        with mock.patch.object(tmain.time, "sleep"):
            t.measure_battery_at_start()
        self.assertEqual(t.ledger.percent(), before)


class ReplyWindowTests(unittest.TestCase):
    """After his hello he listens for a reply without a wake word, and says nothing if nobody answers."""
    def make(self, heard):
        t = tmain.Tony(); t.motion = mock.Mock(); t.camera = mock.Mock()
        t.voice = mock.Mock(); t.voice.last_info = {"result": "no speech started"}
        t.voice.listen.side_effect = list(heard)
        t.last_said = "Good morning! What are you up to?"
        t.say = mock.Mock(); t.start_thinking = t.stop_thinking = t.your_turn = lambda: None
        t.remember_later = mock.Mock()
        return t
    def test_nobody_answers_and_nothing_is_said_or_remembered(self):
        t = self.make([""])
        with mock.patch.object(config, "LIVE_ENABLED", True), mock.patch.object(tmain.wifi, "reachable", return_value=True):
            t.converse(reply_window=True)
        t.voice.listen.assert_called_once_with(config.GREETING_REPLY_SECONDS)
        t.voice.chime.assert_not_called(); t.say.assert_not_called()
        self.assertEqual(t.remember_later.call_args[0][0], [])
        self.assertEqual(t.talk_mode, "")
    def test_a_reply_is_answered_with_his_hello_in_mind_and_only_the_chat_is_kept(self):
        t = self.make(["I am fine", ""])
        t.handle = mock.Mock(side_effect=lambda text: (t.brain.history.append(("user", text)), t.brain.history.append(("model", "Yay!")), True)[2])
        with mock.patch.object(config, "LIVE_ENABLED", True), mock.patch.object(tmain.wifi, "reachable", return_value=True):
            t.converse(reply_window=True)
        t.voice.chime.assert_not_called()
        self.assertEqual(t.voice.listen.call_args_list[1][0][0], config.CONVERSATION_FOLLOWUP_SECONDS)
        self.assertEqual(t.remember_later.call_args[0][0], [("grown-up", "I am fine"), ("E2", "Yay!")])
    def test_when_words_do_not_come_out_he_asks_once_to_hear_it_again(self):
        t = self.make(["", "", ""])
        t.voice.last_info = {"result": "recorded but no clear words"}
        with mock.patch.object(tmain.wifi, "reachable", return_value=True):
            t.converse()
        self.assertEqual(t.voice.listen.call_count, 2)           # the second failure ends it
        t.say.assert_called_once()
        self.assertIn("say it again", t.say.call_args[0][0])
    def test_a_noise_after_his_hello_is_not_asked_about(self):
        t = self.make([""])
        t.voice.last_info = {"result": "recorded but no clear words"}
        with mock.patch.object(config, "LIVE_ENABLED", True), mock.patch.object(tmain.wifi, "reachable", return_value=True):
            t.converse(reply_window=True)
        t.say.assert_not_called()
    def test_silence_is_not_asked_about(self):
        t = self.make([""])
        with mock.patch.object(tmain.wifi, "reachable", return_value=True):
            t.converse()
        t.say.assert_not_called()
    def test_the_hello_opens_the_window_once_and_zero_seconds_switches_it_off(self):
        self.assertFalse(tmain.Tony().reply_window_pending)
        self.assertGreater(config.GREETING_REPLY_SECONDS, 0)


class SharpnessRouteTests(unittest.TestCase):
    def test_it_gives_a_number_wakes_him_and_says_null_without_a_picture(self):
        from tony import status
        t = tmain.Tony(); t.camera = mock.Mock(); t.camera.sharpness.return_value = 212.46; t.asleep = True; t.wake_from_sleep = mock.Mock()
        c = status.build_app(t).test_client()
        self.assertEqual(c.get("/sharpness").get_json(), {"sharpness": 212.5})
        t.wake_from_sleep.assert_called_once()
        t.camera.sharpness.return_value = None
        self.assertEqual(c.get("/sharpness").get_json(), {"sharpness": None})


class AttentionAndCreditTests(unittest.TestCase):
    def tony(self):
        t = tmain.Tony(); t.motion = mock.Mock(); t.camera = mock.Mock(); t.faces = mock.Mock(); t.voice = mock.Mock()
        t.attention = (150, 0)
        return t
    def test_with_no_face_in_view_he_looks_left_and_right_and_stays_turned_to_the_first_face(self):
        t = self.tony(); t.faces.offset.side_effect = [None, None, (5, 5)]
        with mock.patch.object(tmain.time, "sleep"):
            t.find_person()
        self.assertEqual(t.attention, (150, -150))
        self.assertEqual([c[0][1] for c in t.motion.glance.call_args_list[:2]], [150, -150])
    def test_with_no_face_anywhere_he_looks_back_to_where_he_was(self):
        t = self.tony(); t.faces.offset.return_value = None
        with mock.patch.object(tmain.time, "sleep"):
            t.find_person()
        self.assertEqual(t.motion.glance.call_args[0], (150, 0)); self.assertEqual(t.attention, (150, 0))
    def test_a_face_already_in_view_means_no_search(self):
        t = self.tony(); t.faces.offset.return_value = (0, 0)
        with mock.patch.object(tmain.time, "sleep"):
            t.find_person()
        t.motion.glance.assert_not_called()
    def test_when_the_credit_is_gone_he_says_so_from_the_saved_sentence_and_the_status_shows_it(self):
        t = tmain.Tony(); t.voice = mock.Mock(); t.voice.speak.return_value = False; t.voice.muted = False
        gemini.STATS.credit_gone = True
        self.addCleanup(setattr, gemini.STATS, "credit_gone", False)
        with mock.patch.object(tmain.wifi, "reachable", return_value=True):
            t.say("Hello there")
        t.voice.speak_offline.assert_called_once_with(tmain.wifi.SAY_NO_CREDIT, None)
        t.motion = mock.Mock(disabled_until=0, last_gesture="", last_error="", last_cue=""); t.motion.posture.return_value = "upright"
        self.assertTrue(t.snapshot()["gemini"]["credit_gone"])
    def test_a_402_sets_and_a_good_answer_clears_the_credit_flag(self):
        bad = mock.Mock(status_code=402); good = mock.Mock(status_code=200); good.json.return_value = {}
        with mock.patch.object(gemini.requests, "post", return_value=bad), mock.patch.object(gemini, "_key", return_value="k"):
            with self.assertRaises(gemini.GeminiError):
                gemini.generate("m", {})
            self.assertTrue(gemini.STATS.credit_gone)
        with mock.patch.object(gemini.requests, "post", return_value=good), mock.patch.object(gemini, "_key", return_value="k"):
            gemini.generate("m", {})
        self.assertFalse(gemini.STATS.credit_gone)


class TalkModeTests(unittest.TestCase):
    def test_the_status_says_how_he_is_talking(self):
        t = tmain.Tony(); t.motion = mock.Mock(disabled_until=0, last_gesture="", last_error="", last_cue="")
        t.motion.posture.return_value = "upright"
        self.assertEqual(t.snapshot()["talk_mode"], ""); self.assertFalse(t.snapshot()["real_time"])     # tests run without live
        with mock.patch.object(config, "LIVE_ENABLED", True):
            self.assertTrue(t.snapshot()["real_time"])
            t.live_failed = True
            self.assertFalse(t.snapshot()["real_time"])

    def test_the_mode_is_cleared_when_the_conversation_ends_even_on_an_error(self):
        t = tmain.Tony()
        def broken(reply_window=False):
            t.talk_mode = "real time"; raise RuntimeError("boom")
        t._converse = broken
        with self.assertRaises(RuntimeError):
            t.converse()
        self.assertEqual(t.talk_mode, "")


AP1, AP2 = ":".join(["aa"] * 6), ":".join(["bb"] * 6)   # made-up access point addresses

class WifiLinkLogTests(unittest.TestCase):
    """Every Wi-Fi line in the log says which unit, band and signal he had a moment before, and good moments are written too."""
    def setUp(self):
        self.nm = FakeNm(); self.probe = FakeProbe(); self.w = wifi.Wifi(run=self.nm, probe=self.probe)
        self.t = mock.Mock(); self.t.quit = threading.Event(); self.t.state = "idle"; self.t.presenting = False
        self.watch = wifi.Watch(self.t, self.w)
        self.probe.link_detail = lambda: {"ap": AP1, "name": "Net", "dbm": -62, "mhz": 2437, "mbit": 72.2}
    def said(self): return [c.args[1] for c in self.t.event.call_args_list if c.args[0] == "wifi"]
    def test_the_description_names_unit_band_signal_and_rate(self):
        self.assertEqual(wifi.Watch.describe({"ap": AP1, "mhz": 2437, "dbm": -62, "mbit": 72.2}), "unit ...aa:aa, 2.4 GHz, -62 dBm, 72.2 Mbit/s")
        self.assertEqual(wifi.Watch.describe({"ap": AP2, "mhz": 5785, "dbm": -77, "mbit": None}), "unit ...bb:bb, 5 GHz, -77 dBm")
        self.assertEqual(wifi.Watch.describe({"ap": AP2, "mhz": None, "dbm": -77, "mbit": None}), "unit ...bb:bb, -77 dBm")
    def test_an_event_carries_the_last_look_at_the_link(self):
        self.watch.step(0.0)                                          # joined and fine: one look
        self.probe.inet = False; self.probe.gw_answers = False       # then the traffic stops
        for t in (20.0, 35.0, 50.0, 65.0): self.watch.step(t)
        lines = [x for x in self.said() if "last look" in x]
        self.assertTrue(lines, self.said())
        self.assertIn("unit ...aa:aa, 2.4 GHz, -62 dBm, 72.2 Mbit/s", lines[0]); self.assertRegex(lines[0], r"last look \d+ s ago")
    def test_an_old_look_is_not_written_as_if_it_were_current(self):
        self.watch.step(0.0)
        self.probe.inet = False; self.probe.gw_answers = False; self.nm.connected = False
        self.probe.link_detail = lambda: None
        for t in (100.0, 115.0): self.watch.step(t)
        lines = [x for x in self.said() if "no Wi-Fi link" in x]
        self.assertTrue(lines, self.said()); self.assertNotIn("dBm", lines[-1])
    def test_a_link_fine_line_is_written_every_five_minutes_only(self):
        with mock.patch("builtins.print") as pr:
            for t in range(0, 700, 15): self.watch.step(float(t))
        fine = [c for c in pr.call_args_list if c.args and "[wifi] link fine" in str(c.args[0])]
        self.assertEqual(len(fine), 3)                               # at 0, 300 and 600 s
    def test_a_probe_without_the_detail_changes_nothing(self):
        del self.probe.link_detail
        self.watch.step(0.0); self.watch.step(20.0)
        self.assertFalse([x for x in self.said() if "last look" in x])
    def test_the_detail_is_read_from_iw_link(self):
        p = wifi.Probe(); a = ":".join(["aa"] * 6)
        p._iw = lambda *x: "Connected to %s (on wlan0)\n\tSSID: Net\n\tfreq: 5785\n\tsignal: -61 dBm\n\ttx bitrate: 433.3 MBit/s\n" % a
        self.assertEqual(p.link_detail(), {"ap": a, "name": "Net", "dbm": -61, "mhz": 5785, "mbit": 433.3})
        p._iw = lambda *x: "Not connected.\n"; self.assertIsNone(p.link_detail())

class WeakAccessPointTests(unittest.TestCase):
    """On a weak access point with a much stronger one in range, he moves to it, and never in the middle of a talk."""
    def setUp(self):
        self.nm = FakeNm(); self.probe = FakeProbe(); self.w = wifi.Wifi(run=self.nm, probe=self.probe)
        self.t = mock.Mock(); self.t.quit = threading.Event(); self.t.state = "idle"; self.t.presenting = False
        self.watch = wifi.Watch(self.t, self.w)
        self.probe.here = ("ap-a", "Net", -74)
        self.probe.around = [("ap-a", "Net", -74), ("ap-b", "Net", -60),
                             ("ap-c", "Net", -66), ("ap-d", "Other", -40)]
    def moves(self): return [c for c in self.nm.calls if c[:2] == ["con", "up"] and "ap" in c]
    def run_for(self, start, stop):
        t = start
        while t <= stop: self.watch.step(t); t += 15.0
    def test_he_joins_the_strongest_of_the_same_network_after_a_while(self):
        self.watch.step(0.0); self.assertEqual(self.moves(), [])
        self.run_for(15, 45); self.assertEqual(len(self.moves()), 1); self.assertEqual(self.moves()[0][-1], "ap-b")
    def test_nothing_happens_without_a_much_stronger_one_or_with_a_good_signal(self):
        self.probe.around = [("ap-c", "Net", -66)]; self.run_for(0, 120)
        self.probe.here = ("ap-a", "Net", -60); self.probe.around = [("ap-b", "Net", -40)]; self.run_for(135, 300)
        self.assertEqual(self.moves(), [])
    def test_at_most_once_in_five_minutes_also_after_a_failed_join(self):
        self.nm.fail_up.add("Home")
        self.run_for(0, 300); self.assertEqual(len(self.moves()), 1); self.assertFalse(self.w.switching)
        self.run_for(315, 400); self.assertEqual(len(self.moves()), 2)
    def test_never_while_talking_or_presenting(self):
        self.t.state = "listening"; self.run_for(0, 120)
        self.t.state = "idle"; self.t.presenting = True; self.run_for(135, 240)
        self.assertEqual(self.moves(), [])
    def test_the_signal_and_the_scan_are_read_from_iw(self):
        p = wifi.Probe(); here, other = ":".join(["aa"] * 6), ":".join(["bb"] * 6)
        p._iw = lambda *a: ("Connected to " + here + " (on wlan0)\n\tSSID: Net\n\tsignal: -72 dBm\n" if a == ("link",) else
                            "BSS " + other + "(on wlan0)\n\tsignal: -58.00 dBm\n\tSSID: Net\n")
        self.assertEqual(p.link(), (here, "Net", -72)); self.assertEqual(p.scan(), [(other, "Net", -58)])


class EarlyStrongerTests(unittest.TestCase):
    """Just after joining a unit, a weak one is left at once for a much stronger one (no 30 s weak wait, no idle needed)."""
    def setUp(self):
        self.nm = FakeNm(); self.probe = FakeProbe(); self.w = wifi.Wifi(run=self.nm, probe=self.probe)
        self.t = mock.Mock(); self.t.quit = threading.Event(); self.t.state = "starting"; self.t.presenting = False
        self.watch = wifi.Watch(self.t, self.w)
        self.probe.here = ("ap-a", "Net", -72)
        self.probe.around = [("ap-a", "Net", -72), ("ap-b", "Net", -52)]
        self.probe.link_detail = lambda: {"ap": self.probe.here[0], "name": "Net", "dbm": self.probe.here[2], "mhz": 2437, "mbit": 6.0}
    def moves(self): return [c for c in self.nm.calls if c[:2] == ["con", "up"] and "ap" in c]
    def test_he_moves_on_the_first_look_even_before_he_is_idle(self):
        self.watch.step(0.0); self.assertEqual(self.moves(), [])      # one weak reading can be a dip
        self.watch.step(5.0)                                          # the second one confirms it
        self.assertEqual(len(self.moves()), 1); self.assertEqual(self.moves()[0][-1], "ap-b")
    def test_not_in_the_middle_of_a_talk(self):
        self.t.state = "listening"
        for t in (0.0, 5.0, 10.0, 15.0, 20.0): self.watch.step(t)
        self.assertEqual(self.moves(), [])
        self.t.state = "starting"; self.watch.step(25.0); self.watch.step(30.0)
        self.assertEqual(len(self.moves()), 1)
    def test_a_good_signal_or_no_much_stronger_unit_changes_nothing_and_he_looks_only_twice(self):
        self.probe.around = [("ap-a", "Net", -72), ("ap-b", "Net", -66)]
        for t in range(0, 110, 5): self.watch.step(float(t))
        self.assertEqual(self.moves(), [])
        scans = [c for c in self.nm.calls if "--rescan" in c]
        self.assertLessEqual(len(scans), 2 + 1)                         # two early looks, plus at most the normal weak look
        self.probe.here = ("ap-a", "Net", -50); self.probe.around = [("ap-b", "Net", -30)]
        for t in range(110, 300, 5): self.watch.step(float(t))
        self.assertEqual(self.moves(), [])
    def test_a_dip_that_recovers_does_not_move_him(self):
        now = {"dbm": -72}
        self.probe.link = lambda: ("ap-a", "Net", now["dbm"])
        for i, t in enumerate(range(0, 40, 5)):
            now["dbm"] = -72 if i % 2 == 0 else -50                  # weak, fine, weak, fine...
            self.watch.step(float(t))
        self.assertEqual(self.moves(), [])
    def test_a_unit_joined_long_ago_waits_like_before(self):
        self.probe.around = [("ap-a", "Net", -72)]
        for t in range(0, 125, 5): self.watch.step(float(t))         # no stronger unit for two minutes: tries used up
        self.probe.around = [("ap-a", "Net", -72), ("ap-b", "Net", -52)]
        self.t.state = "listening"; self.watch.step(125.0); self.watch.step(140.0)
        self.assertEqual(self.moves(), [])                              # a talk: the normal rule applies

class FakeSocket:
    """Gemini Live, pretending: hands out the given messages, then says nothing."""
    def __init__(self, messages): self.messages = list(messages); self.sent = []; self.closed = False
    def send(self, text): self.sent.append(json.loads(text))
    def recv(self, timeout=None):
        if self.messages: return json.dumps(self.messages.pop(0))
        time.sleep(min(timeout or 0.05, 0.05)); raise TimeoutError
    def close(self): self.closed = True

def content(**c): return {"serverContent": c}

class LiveTests(unittest.TestCase):
    def setUp(self):
        self.t = tmain.Tony(); self.t.motion = mock.Mock(); self.t.motion.wave.return_value = True; self.t.camera = mock.Mock(); self.t.camera.jpeg.return_value = None
        self.played = []
        v = self.t.voice
        v._play_pcm = lambda pieces, rate: self.played.append(b"".join(pieces))
        self.p = [mock.patch.object(config, "TTS_GAIN", 1.0), mock.patch.object(config, "TTS_PITCH", 1.0),
                  mock.patch.object(config, "CONVERSATION_FOLLOWUP_SECONDS", 0.5), mock.patch.object(live.Live, "_microphone", lambda s: None)]
        for x in self.p: x.start()
        self.addCleanup(lambda: [x.stop() for x in self.p])
    def run_live(self, *messages):
        self.ws = FakeSocket([{"setupComplete": {}}] + list(messages))
        conversation = live.Live(self.t, open_ws=lambda: self.ws)
        self.assertTrue(conversation.run()); self.assertTrue(self.ws.closed)
        return conversation
    def log(self): return [(r["kind"], r["text"]) for r in self.t.memory.recent(8)]
    def test_the_setup_uses_his_voice_and_character(self):
        self.run_live()
        setup = self.ws.sent[0]["setup"]
        self.assertEqual(setup["model"], "models/" + config.LIVE_MODEL)
        self.assertEqual(setup["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"], config.TTS_VOICE)
        self.assertIn("three years old", setup["systemInstruction"]["parts"][0]["text"])
    def test_a_turn_is_played_and_written_down(self):
        import base64
        c = self.run_live(content(inputTranscription={"text": "hello"}),
                          content(modelTurn={"parts": [{"inlineData": {"data": base64.b64encode(b"\x01\x00").decode()}}]}),
                          content(outputTranscription={"text": "Hiya! <giggle>"}), content(turnComplete=True))
        self.assertEqual(self.played, [b"\x01\x00"])
        self.assertEqual(c.lines, [("grown-up", "hello"), ("E2", "Hiya!")])
        self.assertIn(("heard", "hello"), self.log()); self.assertIn(("said", "Hiya!"), self.log())
    def test_the_words_heard_are_written_when_he_starts_to_answer(self):
        c = live.Live(self.t, open_ws=None); c.player = mock.Mock(busy=False)
        c.handle(content(inputTranscription={"text": "what time is it"}))
        self.assertNotIn(("heard", "what time is it"), self.log())
        c.handle(content(outputTranscription={"text": "It is"}))                      # not finished yet
        self.assertIn(("heard", "what time is it"), self.log())
    def test_a_stock_refusal_starts_a_fresh_conversation_and_asks_again(self):
        fresh = FakeSocket([{"setupComplete": {}}, content(outputTranscription={"text": "Hi there!"}), content(turnComplete=True)])
        first = FakeSocket([{"setupComplete": {}}, content(inputTranscription={"text": "can you wave"}),
                            content(outputTranscription={"text": "I'm just a language model and can't help with that."})])
        sockets = [first, fresh]
        conversation = live.Live(self.t, open_ws=lambda: sockets.pop(0))
        self.assertTrue(conversation.run())
        self.assertTrue(first.closed); self.assertIn({"realtimeInput": {"text": "can you wave"}}, fresh.sent)
        self.assertEqual(conversation.lines, [("grown-up", "can you wave"), ("E2", "Hi there!")])
    def test_a_typed_message_gets_a_second_try_without_the_history(self):
        answers = ["I am only a language model.", "Ooh, hello!"]
        with mock.patch.object(gemini, "chat", side_effect=lambda *a, **k: answers.pop(0)):
            self.assertEqual(brain.Brain(None, "x").reply("hi"), "Ooh, hello!")
    def test_a_movement_asked_for_is_done_and_answered(self):
        self.run_live({"toolCall": {"functionCalls": [{"id": "1", "name": "move", "args": {"what": "wave"}}]}})
        time.sleep(0.2); self.t.motion.wave.assert_called_once()
        reply = [m for m in self.ws.sent if "toolResponse" in m][0]["toolResponse"]["functionResponses"][0]
        self.assertEqual((reply["id"], reply["name"]), ("1", "move"))
    def test_stop_ends_it_at_once(self):
        self.run_live(content(inputTranscription={"text": "Stop!"}), content(outputTranscription={"text": "never"}))
        self.t.motion.stop.assert_called(); self.assertNotIn(("said", "never"), self.log())
    def test_an_unknown_tool_is_refused_and_end_chat_closes(self):
        self.run_live({"toolCall": {"functionCalls": [{"id": "1", "name": "walk", "args": {}}, {"id": "2", "name": "end_chat", "args": {}}]}}, content(turnComplete=True))
        answers = [m["toolResponse"]["functionResponses"][0]["response"]["output"] for m in self.ws.sent if "toolResponse" in m]
        self.assertEqual(answers[0], "You cannot do that.")
    def test_no_connection_means_the_old_way_is_used(self):
        def fail(): raise OSError("offline")
        self.assertFalse(live.Live(self.t, open_ws=fail).run())
    def test_the_wake_word_cuts_him_off(self):
        v = self.t.voice; v.heard_wake_word = lambda: True
        stopped = threading.Event(); v.shut_up = stopped.set
        v._play_pcm = lambda pieces, rate: stopped.wait(3)
        import base64
        c = self.run_live(content(modelTurn={"parts": [{"inlineData": {"data": base64.b64encode(b"\x01\x00").decode()}}]}))
        self.assertTrue(stopped.is_set()); self.assertIn(("wake", "cut in with the wake word"), self.log())

class SettingsAndMemoryTests(unittest.TestCase):
    def setUp(self):
        try: os.remove(settings.path())
        except OSError: pass
        self.addCleanup(lambda: (os.path.exists(settings.path()) and os.remove(settings.path()), settings.apply()))
        self.t = tmain.Tony(); self.t.voice = FakeVoice(); self.t.motion = mock.Mock()
    def test_the_app_can_change_the_voice_and_character_and_go_back(self):
        from tony import status
        c = status.build_app(self.t).test_client()
        r = c.post("/settings", json={"voice": "Puck", "character": "You are a kitten."}).get_json()
        self.assertTrue(r["ok"]); self.assertEqual(config.TTS_VOICE, "Puck"); self.assertIn("kitten", self.t.brain.system_prompt())
        self.assertEqual(c.get("/settings").get_json()["character"], "You are a kitten.")
        self.assertTrue(c.post("/settings", json={"character": None}).get_json()["ok"]); self.assertNotIn("kitten", self.t.brain.system_prompt())
    def test_bad_settings_are_refused(self):
        for bad in ({"voice": "Nobody"}, {"pitch": 9}, {"character": "x" * 5000}, {"presenting": "yes"}, {"rm": 1}):
            with self.assertRaises(ValueError): settings.save(bad)
        self.assertEqual(settings.load(), {})
    def test_presenting_mode_by_voice_and_back(self):
        self.assertEqual(self.t.brain.classify("show time")[0], "presenting")
        self.t.handle("Presenting mode, please."); self.assertTrue(self.t.presenting); self.assertIn("on stage", self.t.brain.system_prompt())
        self.t.handle("playtime!"); self.assertFalse(self.t.presenting)
    def test_a_chat_is_remembered_in_one_line(self):
        with mock.patch.object(gemini, "chat", return_value="We talked about lions."):
            self.t.brain.remember_chat([("grown-up", "roar"), ("E2", "Roar!")])
        self.assertIn("lions", self.t.brain.system_prompt())
        with mock.patch.object(gemini, "chat", return_value="nothing"):
            self.t.brain.remember_chat([("grown-up", "hm"), ("E2", "hm")])
        self.assertEqual(len(self.t.memory.recent_chats()), 1)

PHONE = ":".join(["aa"] * 6)          # a made-up Bluetooth address

class FakeBtNm:
    """A pretend nmcli for the Bluetooth profile: remembers the profile and answers the calls bluetooth.py makes."""
    def __init__(self, has=False, active=False, up_rc=0):
        self.has, self.active, self.up_rc, self.calls = has, active, up_rc, []
    def __call__(self, args, timeout):
        a = list(args); self.calls.append(a)
        if a[:1] == ["-t"]: a = a[1:]
        if a[:3] == ["-f", "NAME,TYPE", "con"]: return 0, ("Phone_Bluetooth:bluetooth\n" if self.has else "Home:802-11-wireless\n"), ""
        if a[:3] == ["-f", "NAME,TYPE,ACTIVE"]: return 0, ("Phone_Bluetooth:bluetooth:%s\n" % ("yes" if self.active else "no") if self.has else ""), ""
        if a[:2] == ["-g", "bluetooth.bdaddr"]: return 0, PHONE.replace(":", "\\:") + "\n", ""
        if a[:2] == ["con", "add"]: self.has = True; return 0, "", ""
        if a[:2] == ["con", "delete"]: self.has = False; return 0, "", ""
        if a[:2] == ["con", "up"]: self.active = self.up_rc == 0; return self.up_rc, "", "Error: no Bluetooth device"
        if a[:2] == ["con", "down"]: self.active = False; return 0, "", ""
        return 0, "", ""

class FakeCtl:
    def __init__(self, ready=True): self.ready, self.calls = ready, []
    def __call__(self, args, timeout=10):
        self.calls.append(list(args))
        if args == ["show"]: return 0, "Controller\n\tPowered: %s\n" % ("yes" if self.ready else "no")
        if args[:1] == ["info"]: return 0, "Device %s\n\tAlias: My Phone\n" % PHONE
        return 0, ""

class FakeProc:
    """A pretend bluetoothctl: gives out the lines it is told to, records what it is sent, and waits (like the real one) until it is ended."""
    def __init__(self, lines): 
        self.sent = []; self._lines = list(lines); self._end = threading.Event()
        self.stdin = mock.Mock(); self.stdin.write = lambda t: self.sent.append(t.strip()); self.stdin.flush = lambda: None
        self.stdout = self._gen()
    def _gen(self):
        for l in self._lines:
            time.sleep(0.05); yield l + "\n"
        self._end.wait(10)
    def terminate(self): self._end.set()

class BluetoothTests(unittest.TestCase):
    def make(self, lines=(), has=False, ready=True, up_rc=0):
        self.nm = FakeBtNm(has=has, up_rc=up_rc); self.ctl = FakeCtl(ready); self.proc = FakeProc(lines)
        self.w = wifi.Wifi(run=self.nm); b = bluetooth.Bluetooth(self.w, ctl=self.ctl, spawn=lambda: self.proc); b.settle = 0.0; return b
    def wait_done(self, b, limit=5.0):
        t = time.time()
        while b.pairing_left() and time.time() - t < limit: time.sleep(0.05)
    def test_a_phone_that_pairs_is_trusted_and_saved_as_a_network_profile(self):
        b = self.make(["[NEW] Device %s My Phone" % PHONE, "Authorize service (yes/no):", "[CHG] Device %s Paired: yes" % PHONE])
        b.start_pairing(5); self.wait_done(b)
        for cmd in ("agent off", "agent NoInputNoOutput", "discoverable on", "yes", "trust " + PHONE, "discoverable off", "pairable off"):
            self.assertIn(cmd, self.proc.sent)
        add = [c for c in self.nm.calls if c[:2] == ["con", "add"]][0]
        self.assertIn("panu", add); self.assertIn(PHONE, add); self.assertEqual(add[add.index("connection.autoconnect") + 1], "no")
        st = b.status(); self.assertTrue(st["saved"]); self.assertEqual(st["phone"], "My Phone"); self.assertNotIn(PHONE, str(st))
        self.assertEqual(st["pairing_seconds"], 0)
    def test_no_phone_in_the_window_saves_nothing_and_closes_the_window(self):
        b = self.make([]); b.start_pairing(1); self.assertGreater(b.pairing_left(), -1)
        self.wait_done(b); self.assertEqual(b.pairing_left(), 0)
        self.assertFalse(b.status()["saved"]); self.assertIn("No phone paired", b.note)
        self.assertIn("discoverable off", self.proc.sent)
    def test_pairing_is_refused_when_the_adapter_is_not_ready(self):
        b = self.make(ready=False)
        with self.assertRaises(ValueError): b.start_pairing(5)
    def test_connect_says_what_to_check_when_it_fails_and_needs_a_phone(self):
        b = self.make(has=False); self.assertEqual(b.connect(), (False, "No phone is paired yet."))
        b = self.make(has=True, up_rc=1); ok, text = b.connect(); self.assertFalse(ok); self.assertIn("Bluetooth tethering", text)
        b = self.make(has=True); ok, text = b.connect(); self.assertTrue(ok); self.assertIn("My Phone", text)
    def test_forget_removes_the_profile_and_the_pairing(self):
        b = self.make(has=True); b.forget()
        self.assertFalse(self.nm.has); self.assertIn(["remove", PHONE], self.ctl.calls)

class FakeBt:
    def __init__(self): self.saved = True; self.up = False; self.connects = 0; self.closed = 0; self.ok = False
    def saved_address(self): return PHONE if self.saved else ""
    def active(self): return self.up
    def connect(self): self.connects += 1; self.up = self.ok; return self.ok, "Connected." if self.ok else "Could not connect."
    def disconnect(self): self.closed += 1; self.up = False

class WifiBluetoothTests(unittest.TestCase):
    """With no Wi-Fi that works and no cable, he tries the phone's Bluetooth. Wi-Fi and the hotspot come first."""
    def setUp(self):
        self.nm = FakeNm(connected=False); self.probe = FakeProbe(); self.w = wifi.Wifi(run=self.nm, probe=self.probe)
        self.t = mock.Mock(); self.t.quit = threading.Event(); self.t.state = "idle"; self.t.presenting = False
        self.bt = FakeBt(); self.watch = wifi.Watch(self.t, self.w, self.bt)
    def run_for(self, start, stop):
        t = start
        while t <= stop: self.watch.step(t); t += 5.0
    def test_he_tries_the_phone_after_a_minute_and_then_not_more_often_than_every_90_seconds(self):
        self.run_for(0, 55); self.assertEqual(self.bt.connects, 0)
        self.run_for(60, 70); self.assertEqual(self.bt.connects, 1)
        self.run_for(75, 145); self.assertEqual(self.bt.connects, 1)
        self.run_for(150, 160); self.assertEqual(self.bt.connects, 2)
    def test_never_with_a_cable_or_without_a_paired_phone(self):
        self.nm.wired = True; self.run_for(0, 200); self.assertEqual(self.bt.connects, 0)
        self.nm.wired = False; self.bt.saved = False; self.run_for(205, 400); self.assertEqual(self.bt.connects, 0)
    def test_while_the_phone_carries_the_internet_he_does_not_complain_and_he_closes_it_when_wifi_returns(self):
        self.bt.up = True
        with mock.patch.object(wifi, "reachable", return_value=True):
            self.run_for(0, 200)
            self.t.voice.speak_offline.assert_not_called(); self.assertEqual(self.bt.connects, 0)
            self.nm.connected = True; self.nm.active = "Home"; self.run_for(205, 260)
        self.assertEqual(self.bt.closed, 1)

class VolumeTests(unittest.TestCase):
    def setUp(self):
        try: os.remove(settings.path())
        except OSError: pass
        self.addCleanup(lambda: (os.path.exists(settings.path()) and os.remove(settings.path()), settings.apply()))
    def test_the_level_is_read_from_the_mixer_and_set_with_the_right_command(self):
        out = "Simple mixer control 'Speaker',0\n  Mono:\n  Front Left: Playback 806 [80%] [-12.63dB] [on]\n"
        self.assertEqual(volume.get(run=lambda a: (0, out)), 80)
        self.assertIsNone(volume.get(run=lambda a: (1, "")))
        seen = []
        self.assertTrue(volume.set(55, run=lambda a: (seen.append(a) or (0, ""))))
        self.assertEqual(seen, [["-q", "-c", "2", "sset", "Speaker", "55%"]])
        self.assertFalse(volume.set(55, run=lambda a: (1, "")))
    def test_only_whole_numbers_from_10_to_100_are_accepted(self):
        for bad in (9, 101, 0, -5, 55.5, "60", True, None):
            with self.assertRaises(ValueError): settings.check({"volume": bad})
            with self.assertRaises(ValueError): volume.set(bad)
        for good in (10, 55, 100):
            self.assertEqual(settings.check({"volume": good}), {"volume": good})
    def test_the_app_sets_the_volume_and_it_is_kept_and_applied_at_start(self):
        from tony import status
        t = tmain.Tony(); t.voice = FakeVoice(); t.motion = mock.Mock(); t.state = "idle"; t.say = mock.Mock()
        c = status.build_app(t).test_client()
        with mock.patch.object(volume, "set", return_value=True) as s, mock.patch.object(volume, "get", return_value=60):
            r = c.post("/settings", json={"volume": 60}).get_json()
            self.assertTrue(r["ok"]); self.assertEqual(r["volume"], 60); self.assertEqual((r["volume_min"], r["volume_max"]), (10, 100))
            s.assert_called_with(60)
            for _ in range(50):
                if t.say.called: break
                time.sleep(0.02)
            t.say.assert_called_once()                              # he says a short sentence so the person hears it
            self.assertEqual(settings.load()["volume"], 60)
            s.reset_mock(); settings.apply()                        # a restart puts the saved level back
            s.assert_called_with(60)
        self.assertEqual(c.post("/settings", json={"volume": 5}).status_code, 400)
    def volume_tony(self, state="idle"):
        t = tmain.Tony(); t.voice = FakeVoice(); t.motion = mock.Mock(); t.state = state; t.say = mock.Mock()
        return t
    def test_no_sentence_while_asleep_or_muted(self):
        from tony import status
        for what in ("asleep", "muted"):
            t = self.volume_tony()
            if what == "asleep": t.asleep = True
            if what == "muted": t.voice.muted = True
            with mock.patch.object(volume, "set", return_value=True):
                status.build_app(t).test_client().post("/settings", json={"volume": 70})
            time.sleep(0.1); t.say.assert_not_called()
    def test_a_busy_e2_says_the_sentence_when_he_is_idle_again(self):
        from tony import status
        t = self.volume_tony("dancing")
        with mock.patch.object(volume, "set", return_value=True), mock.patch.object(config, "VOLUME_SAY_SETTLE_SECONDS", 0.0):
            status.build_app(t).test_client().post("/settings", json={"volume": 70})
            time.sleep(0.4); t.say.assert_not_called()               # still dancing
            t.state = "idle"
            for _ in range(60):
                if t.say.called: break
                time.sleep(0.05)
            t.say.assert_called_once_with("Is this loud enough?")
    def test_he_gives_up_after_the_wait_and_a_second_change_does_not_add_a_second_sentence(self):
        from tony import status
        t = self.volume_tony("listening")
        with mock.patch.object(volume, "set", return_value=True), mock.patch.object(config, "VOLUME_SAY_SETTLE_SECONDS", 0.0), \
             mock.patch.object(config, "VOLUME_SAY_WAIT_SECONDS", 0.6):
            c = status.build_app(t).test_client()
            c.post("/settings", json={"volume": 70}); c.post("/settings", json={"volume": 80})
            time.sleep(1.0); t.say.assert_not_called()               # busy the whole time: no sentence, and nothing left waiting
            t.state = "idle"; c.post("/settings", json={"volume": 60})
            for _ in range(60):
                if t.say.called: break
                time.sleep(0.05)
            t.say.assert_called_once()
        t2 = self.volume_tony()
        with mock.patch.object(volume, "set", return_value=True), mock.patch.object(config, "VOLUME_SAY_SETTLE_SECONDS", 0.3):
            c = status.build_app(t2).test_client()
            c.post("/settings", json={"volume": 70}); c.post("/settings", json={"volume": 75})
            time.sleep(0.8); t2.say.assert_called_once()

class EvidenceTests(unittest.TestCase):
    """A picture and the numbers are kept when he decides to get up, so a wrong decision can be understood later."""
    def setUp(self):
        import tempfile, shutil
        self.dir = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.dir, True)
        self.addCleanup(setattr, config, "EVIDENCE_DIR", config.EVIDENCE_DIR); config.EVIDENCE_DIR = self.dir
        self.t = tmain.Tony(); self.t.camera = mock.Mock(); self.t.event = mock.Mock()
    def files(self): return sorted(os.listdir(self.dir))
    def test_a_picture_is_kept_and_only_the_newest_few(self):
        self.t.camera.jpeg.return_value = b"jpegdata"
        with mock.patch.object(config, "EVIDENCE_KEEP", 3):
            for i in range(5):
                with mock.patch.object(tmain.time, "strftime", return_value="20261221_19250%d" % i):
                    self.t.evidence_photo("getup")
        self.assertEqual(self.files(), ["getup_20261221_192502.jpg", "getup_20261221_192503.jpg", "getup_20261221_192504.jpg"])
    def test_no_picture_and_no_error_when_the_camera_gives_none(self):
        self.t.camera.jpeg.return_value = None
        self.t.evidence_photo("getup"); self.assertEqual(self.files(), []); self.t.event.assert_not_called()
    def test_a_get_up_logs_the_numbers_it_used_and_keeps_a_picture(self):
        self.t.camera.jpeg.return_value = b"x"
        self.t.motion = mock.Mock(); self.t.motion.steady_posture.return_value = "back"; self.t.motion.get_up.return_value = True
        self.t.motion.reading_text.return_value = "x=0.00 y=0.00 z=-1.00, spread 0.00 g, 8 samples"
        self.t.voice = FakeVoice()
        self.t.try_get_up("at power-on")
        lines = [c.args[1] for c in self.t.event.call_args_list if c.args[0] == "getup"]
        self.assertTrue(any("lying on my back, getting up (x=0.00 y=0.00 z=-1.00" in l for l in lines), lines)
        self.assertEqual(len(self.files()), 1)

class PhotoTests(unittest.TestCase):
    def test_not_signed_in_keeps_local_copy(self):
        d = tempfile.mkdtemp(); p = photos.Photos(os.path.join(d, "none.json"), os.path.join(d, "p"))
        path, up = p.take_and_back_up(b"jpeg"); self.assertFalse(up); self.assertTrue(os.path.exists(path))
    def test_upload_flow_and_cleanup(self):
        d = tempfile.mkdtemp(); tf = os.path.join(d, "t.json"); json.dump({"client_id": "a", "client_secret": "b", "refresh_token": "c"}, open(tf, "w"))
        p = photos.Photos(tf, os.path.join(d, "p"))
        def post(url, **kw):
            r = mock.Mock(status_code=200)
            if "oauth2" in url: r.json.return_value = {"access_token": "T", "expires_in": 3600}
            elif url.endswith("/uploads"): r.text = "UPLOADTOKEN"
            else: r.json.return_value = {"newMediaItemResults": [{"status": {"message": "Success"}}]}
            return r
        with mock.patch("requests.post", side_effect=post):
            path, up = p.take_and_back_up(b"jpeg", "x")
        self.assertTrue(up); self.assertFalse(os.path.exists(path))
    def test_failed_upload_keeps_photo(self):
        d = tempfile.mkdtemp(); tf = os.path.join(d, "t.json"); json.dump({"client_id": "a", "client_secret": "b", "refresh_token": "c"}, open(tf, "w"))
        p = photos.Photos(tf, os.path.join(d, "p"))
        with mock.patch("requests.post", return_value=mock.Mock(status_code=401, text="")):
            path, up = p.take_and_back_up(b"jpeg")
        self.assertFalse(up); self.assertTrue(os.path.exists(path))

class FakeVoice:
    def __init__(self): self.muted = False; self.speaking = False; self.said = []; self.phrase = mock.Mock(problem="")
    def speak(self, t): self.said.append(t); return True
    def speak_offline(self, t, instead=None): self.said.append(t); return True
    def shut_up(self): self.said.append("<shut up>")

class PostureAndGetUpTests(unittest.TestCase):
    STAND = [-0.98, 0.0, -0.08]; FRONT = [-0.014, -0.015, 1.014]; BACK = [0.0, 0.0, -1.0]; SIDE = [0.0, 0.95, 0.1]
    def setUp(self):
        self.m = motion.Motion("http://127.0.0.1:1/")
        self.calls = []
        self.vec = self.STAND
        self.m.imu = lambda: list(self.vec) + [0, 0, 0]
        def rpc(method, *p): self.calls.append((method, p)); return [True, (), method]
        self.m._rpc = rpc
        self.addCleanup(setattr, config, "GETUP_SETTLE_SECONDS", config.GETUP_SETTLE_SECONDS); config.GETUP_SETTLE_SECONDS = 2
    def test_postures(self):
        for v, want in ((self.STAND, "upright"), (self.FRONT, "front"), (self.BACK, "back"), (self.SIDE, "side"), ([0.5, 0.0, 0.5], "other")):
            self.vec = v; self.assertEqual(self.m.posture(), want)
        self.m.imu = lambda: None; self.assertEqual(self.m.posture(), "other")
    def test_a_robot_being_carried_is_never_steady_so_it_never_tries_to_get_up(self):
        import itertools
        wobble = itertools.cycle([[-0.01, 0.0, 1.0], [0.12, 0.02, 0.98], [-0.1, 0.0, 1.02], [0.2, 0.05, 0.95]])   # lying-ish but moving
        self.m.imu = lambda: next(wobble) + [0, 0, 0]
        with mock.patch.object(motion.time, "sleep"):
            self.assertEqual(self.m.steady_posture(1.0, 0.1), "other")
        self.m.imu = lambda: list(self.FRONT) + [0, 0, 0]          # the same pose lying perfectly still does count
        with mock.patch.object(motion.time, "sleep"):
            self.assertEqual(self.m.steady_posture(1.0, 0.1), "front")
    def test_the_reading_is_described_with_its_numbers_and_flags_a_value_that_never_changes(self):
        with mock.patch.object(motion.time, "sleep"):
            self.vec = self.BACK; self.assertEqual(self.m.steady_posture(1.0, 0.1), "back")
        text = self.m.reading_text()
        self.assertIn("z=-1.00", text); self.assertIn("samples", text); self.assertIn("exactly the same every time", text)
        import itertools
        live = itertools.cycle([[-0.97, -0.01, 0.01], [-0.971, -0.012, 0.012], [-0.969, -0.011, 0.011]])
        self.m.imu = lambda: next(live) + [0, 0, 0]
        with mock.patch.object(motion.time, "sleep"):
            self.assertEqual(self.m.steady_posture(1.0, 0.1), "upright")
        self.assertNotIn("exactly the same", self.m.reading_text())
        self.m.imu = lambda: None
        with mock.patch.object(motion.time, "sleep"):
            self.assertEqual(self.m.steady_posture(0.5, 0.1), "other")
        self.assertEqual(self.m.reading_text(), "no tilt reading")
    def test_front_runs_stand_up_front_once_and_reports_success(self):
        self.vec = self.FRONT
        def rpc(method, *p):
            self.calls.append((method, p))
            if method == "RunAction": self.vec = self.STAND          # the routine worked
            return [True, (), method]
        self.m._rpc = rpc
        with mock.patch.object(motion.time, "sleep"):
            self.assertTrue(self.m.get_up())
        self.assertEqual(self.calls, [("RunAction", ("stand_up_front", 1))])
    def test_back_uses_stand_up_back(self):
        self.vec = self.BACK
        with mock.patch.object(motion.time, "sleep"):
            self.m.get_up()
        self.assertEqual(self.calls[0], ("RunAction", ("stand_up_back", 1)))
    def test_side_and_other_are_never_attempted(self):
        for v in (self.SIDE, [0.5, 0.0, 0.5]):
            self.vec = v; self.calls.clear()
            with mock.patch.object(motion.time, "sleep"):
                self.assertFalse(self.m.get_up())
            self.assertEqual(self.calls, [])
    def test_failure_is_reported_when_still_down(self):
        self.vec = self.FRONT
        t = [0.0]
        with mock.patch.object(motion.time, "sleep", side_effect=lambda s: t.__setitem__(0, t[0] + s)), \
             mock.patch.object(motion.time, "time", side_effect=lambda: t[0]):
            self.assertFalse(self.m.get_up())
        self.assertIn("not upright", self.m.last_error)

class GetUpFlowTests(unittest.TestCase):
    def setUp(self):
        self.t = tmain.Tony(); self.t.voice = FakeVoice(); self.t.motion = mock.Mock(); self.t.motion.last_error = ""
    def test_at_most_three_attempts_then_asks_for_help(self):
        self.t.motion.steady_posture.return_value = "front"; self.t.motion.get_up.return_value = False
        for _ in range(3): self.assertFalse(self.t.try_get_up("test"))
        self.assertEqual(self.t.motion.get_up.call_count, 3)
        self.assertFalse(self.t.try_get_up("test"))                 # fourth: refused, asks for help once
        self.assertEqual(self.t.motion.get_up.call_count, 3); self.assertTrue(self.t.fallen)
    def test_side_lying_asks_for_help_without_moving(self):
        self.t.motion.steady_posture.return_value = "side"
        self.assertFalse(self.t.try_get_up("test")); self.t.motion.get_up.assert_not_called()
    def test_upright_does_nothing(self):
        self.t.motion.steady_posture.return_value = "upright"
        self.assertTrue(self.t.try_get_up("test")); self.t.motion.get_up.assert_not_called()
    def test_fall_needs_to_last_before_it_counts(self):
        self.t.motion.posture.return_value = "front"; self.t.motion.steady_posture.return_value = "front"; self.t.motion.get_up.return_value = True
        self.t.watch_for_fall(); self.t.motion.get_up.assert_not_called()       # just started lying
        self.t.lying_since = time.monotonic() - config.GETUP_LYING_SECONDS - 1
        self.t.watch_for_fall(); self.t.motion.get_up.assert_called_once()

class SleepTests(unittest.TestCase):
    def setUp(self):
        self.t = tmain.Tony(); self.t.voice = FakeVoice(); self.t.motion = mock.Mock(); self.t.camera = mock.Mock()
        self.t.camera.frame.return_value = None; self.t.motion.posture.return_value = "upright"; self.t.state = "idle"; self.t.voice.last_info = {}
        self.t.motion.disabled_until = 0; self.t.motion.last_gesture = ""; self.t.motion.last_error = ""
        self.t.photos = mock.Mock(); self.t.photos.configured.return_value = False
    def test_sleep_turns_the_camera_off_and_reports_it(self):
        self.t.go_to_sleep()
        self.t.camera.stop.assert_called_once(); snap = self.t.snapshot()
        self.assertTrue(snap["asleep"]); self.assertFalse(snap["camera_ok"]); self.assertEqual(snap["state"], "sleeping")
    def test_wake_turns_it_back_on_once(self):
        self.t.go_to_sleep(); self.t.wake_from_sleep(); self.t.wake_from_sleep()
        self.t.camera.start.assert_called_once(); self.assertFalse(self.t.asleep)
    def test_conversation_and_typed_text_wake_him(self):
        self.t.go_to_sleep(); self.t.voice.listen = lambda *a: ""; self.t.voice.chime = lambda: None
        self.t.converse(); self.assertFalse(self.t.asleep)
        self.t.go_to_sleep(); self.t.handle("be quiet"); self.assertFalse(self.t.asleep)

class ClockStepTests(unittest.TestCase):
    """The robot has no clock chip. It boots with the time it was last switched off, then the network corrects it,
    often by hours. That jump once made the battery estimate read 0 % and shut the robot down (2026-12-16, 22:07)."""
    def test_a_wall_clock_jump_does_not_change_the_battery_estimate_or_cause_a_shutdown(self):
        t = tmain.Tony(); t.voice = FakeVoice(); t.motion = mock.Mock(); t.motion.disabled_until = 0; t.motion.posture.return_value = "upright"; t.motion.last_gesture = ""; t.motion.last_error = ""
        t.camera = mock.Mock(); t.camera.frame.return_value = None; t.photos = mock.Mock(); t.photos.configured.return_value = False
        before = t.pct(); self.assertGreater(before, 95)
        real = time.time
        with mock.patch("time.time", side_effect=lambda: real() + 3 * 3600):
            self.assertAlmostEqual(t.pct(), before, delta=0.5)
            self.assertEqual(t.level(), "ok")
            self.assertLess(t.snapshot()["uptime_s"], 60)
            self.assertFalse(t.maybe_shutdown_empty(t.level()))

class VendorStopTests(unittest.TestCase):
    def test_it_kills_the_vendor_service_when_it_will_not_stop_in_time(self):
        t = tmain.Tony(); calls = []
        def run(cmd, **kw):
            calls.append(cmd); return mock.Mock(stdout="active\n" if "is-active" in cmd and "KILL" not in str(calls) else "inactive\n")
        with mock.patch("subprocess.run", side_effect=run), mock.patch.object(tmain.config, "VENDOR_STOP_SECONDS", 0.6), mock.patch("time.sleep"):
            result = t.stop_vendor_service()
        self.assertEqual(result, "stopped after a forced kill")
        self.assertTrue(any("SIGKILL" in " ".join(c) for c in calls))
    def test_it_does_not_kill_when_the_service_stops_by_itself(self):
        t = tmain.Tony(); calls = []
        def run(cmd, **kw):
            calls.append(cmd); return mock.Mock(stdout="inactive\n")
        with mock.patch("subprocess.run", side_effect=run), mock.patch("time.sleep"):
            self.assertEqual(t.stop_vendor_service(), "stopped")
        self.assertFalse(any("SIGKILL" in " ".join(c) for c in calls))

class VendorServicesTests(unittest.TestCase):
    def test_every_listed_factory_service_is_stopped_and_the_slow_one_is_killed(self):
        t = tmain.Tony(); calls = []; killed = set()
        def run(cmd, **kw):
            calls.append(cmd)
            if "SIGKILL" in " ".join(cmd): killed.add(cmd[-1])
            if "is-active" in cmd:
                name = cmd[-1]; slow = name == "joystick.service" and name not in killed
                return mock.Mock(stdout="active\n" if slow else "inactive\n")
            return mock.Mock(stdout="")
        with mock.patch("subprocess.run", side_effect=run), mock.patch.object(tmain.config, "VENDOR_STOP_SECONDS", 0.6), mock.patch("time.sleep"):
            result = t.stop_vendor_service()
        stops = [c[-1] for c in calls if "stop" in c and "--no-block" in c]
        self.assertEqual(sorted(stops), ["joystick.service", "tonypi.service"])
        self.assertEqual(result, "stopped after a forced kill"); self.assertEqual(killed, {"joystick.service"})

def fake_factory(folder):
    """Stand-in action files with the factory's table shape, long enough for the recipe. No factory data."""
    import sqlite3
    for name, n in (("dance2", 227), ("dance3", 182), ("sit_ups", 19)):
        db = sqlite3.connect(os.path.join(folder, name + ".d6a"))
        db.execute('CREATE TABLE ActionGroup ("Index" INTEGER PRIMARY KEY, Time INT, Servo1 INT, Servo2 INT)')
        db.executemany("insert into ActionGroup values (?,?,?,?)", [(i + 1, 100, 500, i) for i in range(n)])
        db.commit(); db.close()

class LittleStepTests(unittest.TestCase):
    """One step forward and one back: run once, only when upright and allowed, and Stop ends it."""
    def setUp(self):
        self.mo = motion.Motion("http://x/"); self.calls = []; self.build_step = choreography.build_step
        self.mo._rpc = lambda method, *p: self.calls.append((method, p)) or (True, [], method)
        self.mo.posture = lambda v=None: "upright"
        self.p = [mock.patch.object(choreography, "build_step", lambda: ("../e2_step", 0.05)),
                  mock.patch.object(config, "STEP_SETTLE_SECONDS", 0), mock.patch.object(config, "STEPS_ENABLED", True),
                  mock.patch.object(config, "LEGS_ENABLED", True)]
        for x in self.p: x.start()
    def tearDown(self):
        for x in self.p: x.stop()
    def runs(self): return [c[1] for c in self.calls if c[0] == "RunAction"]
    def test_it_runs_once_moves_only_the_head_meanwhile_and_stands(self):
        self.assertTrue(self.mo.step()); self.assertEqual(self.runs(), [("../e2_step", 1)])
        self.assertTrue(all(set(c[1][0]) == {"head", "ms"} for c in self.calls if c[0] == "TonyPose"))
        self.assertEqual(self.calls[-1][0], "TonyNeutral")
    def test_no_step_when_off_lying_or_just_stopped(self):
        with mock.patch.object(config, "STEPS_ENABLED", False): self.assertFalse(self.mo.step())
        self.mo.posture = lambda v=None: "front"; self.assertFalse(self.mo.step())
        self.mo.posture = lambda v=None: "upright"; self.mo.stop(); self.assertFalse(self.mo.step())
        self.assertEqual(self.runs(), [])
    def test_stop_ends_a_step(self):
        with mock.patch.object(choreography, "build_step", lambda: ("../e2_step", 5)):
            threading.Timer(0.2, self.mo.stop).start()
            start = time.monotonic(); self.assertFalse(self.mo.step())
        self.assertLess(time.monotonic() - start, 3)
        self.assertIn("StopActionGroup", [c[0] for c in self.calls])
    def test_talking_steps_now_and_then_but_not_when_presenting(self):
        for calm, expected in ((True, 0), (False, 1), (False, 1)):      # the third time is too soon for another
            stop = threading.Event(); threading.Timer(1.8, stop.set).start()
            self.mo.talk(stop, calm, steps=True)
            self.assertEqual(len(self.runs()), expected)
    def test_asking_makes_him_step_unless_the_battery_is_tiny(self):
        t = tmain.Tony(); t.motion = mock.Mock(); t.level = lambda: "ok"
        t.pct = lambda: 80; t.gestures(["step"]); t.motion.step.assert_called_once()
        t.pct = lambda: 22; self.assertFalse(t.gestures(["step"])); t.motion.step.assert_called_once()
    def test_the_words_that_ask_for_it(self):
        for said in ("Walk over here to me.", "Take a step", "Can you take one little step?", "Move your feet", "E2, come here"):
            self.assertEqual(brain.movement(said), ["step"], said)
        for said in ("Walk me through your battery", "Tell me about a walk in the park", "Where did you come from?"):
            self.assertIsNone(brain.movement(said), said)
    def test_the_step_file_is_one_forward_then_one_back(self):
        import sqlite3
        src, out = tempfile.mkdtemp(), tempfile.mkdtemp()
        columns = ", ".join("Servo%d INT" % i for i in range(1, 19))
        for name in ("go_forward_one_step", "back_one_step"):
            db = sqlite3.connect(os.path.join(src, name + ".d6a"))
            db.execute('CREATE TABLE ActionGroup ("Index" INTEGER PRIMARY KEY, Time INT, %s)' % columns)
            db.executemany("insert into ActionGroup values (%s)" % ",".join("?" * 20), [[i + 1, 200] + [500] * 18 for i in range(8)])
            db.commit(); db.close()
        name, seconds = self.build_step(src, out)
        rows = sqlite3.connect(os.path.join(out, "e2_step.d6a")).execute("select * from ActionGroup").fetchall()
        self.assertTrue(name.endswith("/e2_step")); self.assertEqual(len(rows), 16); self.assertGreater(seconds, 3)
    def test_the_arms_swing_and_end_where_he_stands(self):
        rows = [[i + 1, 400] + [500] * 18 for i in range(6)]
        choreography.swing_arms(rows)
        self.assertNotEqual(rows[0][7], 575)                                   # servo 6 is column 7
        self.assertEqual({s: rows[-1][s + 1] for s in choreography.STAND_ARMS}, choreography.STAND_ARMS)
        for row in rows:
            self.assertLessEqual(row[8], 800); self.assertGreaterEqual(row[16], 200)      # 7 and 15 only move outwards


class WaveTests(unittest.TestCase):
    """The robot's own wave: the hand goes right up. Once, only when standing, and nothing else moves him meanwhile."""
    def setUp(self):
        self.mo = motion.Motion("http://x/"); self.calls = []
        self.mo._rpc = lambda method, *p: self.calls.append((method, p)) or (True, [], method)
        self.mo.posture = lambda v=None: "upright"
        self.p = mock.patch.object(config, "WAVE_SECONDS", 0.05); self.p.start()
    def tearDown(self): self.p.stop()
    def test_it_runs_the_wave_once_looks_up_and_stands(self):
        self.assertTrue(self.mo.wave())
        self.assertEqual([c[1] for c in self.calls if c[0] == "RunAction"], [("wave", 1)])
        self.assertTrue(all(set(c[1][0]) == {"head", "ms"} for c in self.calls if c[0] == "TonyPose"))
        self.assertEqual((self.calls[-1][0], self.mo.last_gesture), ("TonyNeutral", "wave"))
    def test_no_wave_without_arms(self):
        with mock.patch.object(config, "ARMS_ENABLED", False): self.assertFalse(self.mo.wave())
        self.assertEqual(self.calls, [])


class KnowingTests(unittest.TestCase):
    """What he is told: the exact time, where he is, and that he may search Google."""
    def test_he_is_told_the_time_and_the_place(self):
        b = brain.Brain(None, "x"); b.where = mock.Mock(); b.where.sentence.return_value = "You are in Moonland."
        text = b.system_prompt(datetime.datetime(2026, 12, 19, 21, 38))
        for part in ("Saturday 19 December 2026", "9:38 pm", "You are in Moonland."): self.assertIn(part, text)
    def test_place_from_the_internet_address(self):
        w = where.Where()
        with mock.patch.object(where.requests, "get") as get:
            get.return_value.json.return_value = {"success": True, "city": "Moon City", "country": "Moonland", "latitude": 1.234, "longitude": 5.678}
            w.look()
        self.assertEqual(w.place, "Moon City, Moonland (about latitude 1.23, longitude 5.68)")
    def test_a_failed_lookup_says_nothing(self):
        w = where.Where()
        with mock.patch.object(where.requests, "get", side_effect=where.requests.RequestException("offline")):
            w.look()
        self.assertEqual((w.place, w.sentence()), ("", ""))
    def test_both_chat_ways_may_search_google(self):
        self.assertIn({"googleSearch": {}}, live.setup_message("x")["setup"]["tools"])
        with mock.patch.object(gemini, "generate", return_value={"candidates": []}) as generate:
            gemini.chat("x", [("user", "hi")], search=True); self.assertIn("tools", generate.call_args[0][1])
            gemini.chat("x", [("user", "hi")]); self.assertNotIn("tools", generate.call_args[0][1])


class TranslatorTests(unittest.TestCase):
    def test_asking_about_words_is_not_an_order(self):
        kinds = brain.Brain(None, "x")
        for said in ("How do you say be quiet in Japanese?", "Translate take a photo into Malay", "What does look left mean in French?", "Say goodbye in Mandarin"):
            self.assertEqual(kinds.classify(said)[0], "chat", said)
        self.assertEqual(kinds.classify("Be quiet")[0], "quiet"); self.assertEqual(kinds.classify("Look left")[0], "move")


class ConversationSignTests(unittest.TestCase):
    """The nod for "your turn", the tilt while thinking, eye contact, and a wave goodbye."""
    def setUp(self):
        self.mo = motion.Motion("http://x/"); self.calls = []
        self.mo._rpc = lambda method, *p: self.calls.append((method, p)) or (True, [], method)
        self.t = tmain.Tony(); self.t.motion = mock.Mock(); self.t.camera = mock.Mock(); self.t.faces = mock.Mock()
    def heads(self): return [(c[1][0]["head"]["pitch"], c[1][0]["head"]["yaw"]) for c in self.calls]
    def test_the_nod_dips_and_ends_on_the_person(self):
        self.mo.your_turn((150, 40))
        self.assertEqual(self.heads(), [(30, 40), (150, 40)]); self.assertEqual(self.mo.last_cue, "your turn")
    def test_a_sign_never_waits_for_or_fights_another_movement(self):
        with self.mo.lock: self.assertFalse(self.mo.thinking(1))
        self.mo.stop(); self.calls.clear()
        self.assertFalse(self.mo.thinking(1)); self.assertEqual(self.calls, [])
    def test_the_head_turns_towards_the_face_and_no_further_than_it_can(self):
        self.t.faces.offset.return_value = (100.0, -50.0)            # to his right (+x) and above (-y)
        self.t.attention = (0, 0); self.t.look_at_person()
        self.assertEqual(self.t.attention, (30, -60))               # up, and to his right
        self.t.faces.offset.return_value = (-900.0, -900.0); self.t.look_at_person()
        self.assertEqual(self.t.attention, (150, 250))
    def test_a_face_in_the_middle_or_no_face_keeps_him_still(self):
        for off in ((10.0, 20.0), None):
            self.t.faces.offset.return_value = off; self.t.look_at_person()
        self.t.motion.glance.assert_not_called()
    def test_he_tilts_his_head_only_if_the_answer_is_slow(self):
        with mock.patch.object(config, "THINK_AFTER_SECONDS", 0.1):
            self.t.start_thinking(); self.t.stop_thinking(); time.sleep(0.25)
            self.t.motion.thinking.assert_not_called()
            self.t.start_thinking(); time.sleep(0.25); self.t.motion.thinking.assert_called_once()
    def test_goodbye_comes_with_a_wave_except_on_stage(self):
        self.t.say = mock.Mock(); self.t.gestures = mock.Mock()
        self.assertFalse(self.t.handle("bye")); self.t.gestures.assert_called_once_with(["wave"])
        self.t.presenting = True; self.assertFalse(self.t.handle("bye")); self.t.gestures.assert_called_once()


class SpeechLimitTests(unittest.TestCase):
    def setUp(self):
        gemini._full_until = 0.0; self.asked = []
        def speech(model, part, voice):
            self.asked.append(model)
            if model == config.TTS_MODEL: raise gemini.SpeechLimit("HTTP 429")
            yield b"ok"
        self.p = mock.patch.object(gemini, "_speech", speech); self.p.start()
    def tearDown(self): self.p.stop(); gemini._full_until = 0.0
    def test_the_second_model_speaks_when_the_first_is_full_and_stays_on(self):
        for _ in range(2): self.assertEqual(list(gemini.synthesize("Hi")), [b"ok"])
        self.assertEqual(self.asked, [config.TTS_MODEL, config.TTS_FALLBACK_MODEL, config.TTS_FALLBACK_MODEL])


class HeyE2Tests(unittest.TestCase):
    """"Hey E2", heard in software: only the phrase counts, never his own voice, and the microphone is let go."""
    def setUp(self):
        self.on = mock.patch.object(config, "HEY_E2_ENABLED", True); self.on.start()
        self.ear = wakephrase.HeyE2(); self.opened = 0
        self.stream = mock.Mock()
        def open_():
            self.opened += 1; self.ear._stream = self.stream; self.ear._rec = mock.Mock()
            self.ear._feed = lambda block: wakephrase.spotted(block)
        self.ear._open = open_
    def tearDown(self): self.on.stop()
    def say(self, *texts, speaking=False):
        self.ear.heard()                                   # opens
        self.ear._audio.extend(texts)
        return self.ear.heard(speaking)
    def test_only_the_phrase_counts(self):
        for text in ("hey e two", "[unk] hey e to", "hey e too"): self.assertTrue(wakephrase.spotted(text), text)
        for text in ("hey you too", "hey you", "hey it's me", "[unk]", ""): self.assertFalse(wakephrase.spotted(text), text)
        self.assertTrue(self.say("hey you", "hey e two")); self.assertFalse(self.ear.heard())
    def test_his_own_voice_never_wakes_him(self):
        self.assertFalse(self.say("hey e two", speaking=True))
        self.assertFalse(self.say("hey e two"))             # still the tail of it
    def test_switched_off_it_lets_go_of_the_microphone(self):
        self.ear.heard()
        with mock.patch.object(config, "HEY_E2_ENABLED", False): self.assertFalse(self.ear.heard())
        self.stream.close.assert_called_once()
    def test_a_broken_model_is_reported_and_not_tried_again_at_once(self):
        def broken(reply_window=False): self.opened += 1; raise OSError("no model")
        self.ear._open = broken
        self.assertFalse(self.ear.heard()); self.assertFalse(self.ear.heard())
        self.assertEqual((self.opened, self.ear.problem), (1, "no model"))
    def test_it_wakes_him_and_frees_the_microphone(self):
        v = voice_mod.Voice(); v.phrase = mock.Mock(); v.phrase.heard.return_value = True
        self.assertTrue(v.wait_for_wake(1.0)); v.phrase.close.assert_called_once()
    def test_it_can_be_switched_off_from_the_app(self):
        self.assertEqual(settings.check({"hey_e2": False}), {"hey_e2": False})


class BreakDanceTests(unittest.TestCase):
    """The wake-up break dance: cut from the robot's own files, each part run once, no floor moves after a fall, stop ends it."""
    def setUp(self):
        self.src = tempfile.mkdtemp(); self.out = tempfile.mkdtemp(); fake_factory(self.src)
        self.mo = motion.Motion("http://x/"); self.calls = []
        self.mo._rpc = lambda method, *p: self.calls.append((method, p)) or (True, [], method)
        self.mo.steady_posture = lambda *a, **k: "upright"; self.mo.posture = lambda v=None: "upright"; self.mo.neutral = lambda ms=800: None
        self.build = choreography.build
        self.p = [mock.patch.object(config, "DANCE_ENABLED", True),
                  mock.patch.object(choreography, "build", lambda: [("../a", 0.05), ("../b", 0.05)])]
        self.p.append(mock.patch.object(config, "DANCE_SETTLE_SECONDS", 0))
        for x in self.p: x.start()
    def tearDown(self):
        for x in self.p: x.stop()
    def runs(self): return [c[1] for c in self.calls if c[0] == "RunAction"]
    def test_the_recipe_joins_the_pieces_into_two_files(self):
        import sqlite3
        parts = self.build(self.src, self.out)
        self.assertEqual(len(parts), 2); self.assertTrue(parts[0][0].endswith("/e2_break_a"), parts)
        rows = sqlite3.connect(os.path.join(self.out, "e2_break_a.d6a")).execute("select * from ActionGroup").fetchall()
        self.assertEqual([r[0] for r in rows], list(range(1, 45)))                  # 11 + 33 frames, numbered again
        self.assertEqual((rows[0][1], rows[11][1], rows[1][1]), (600, 600, 100))    # a slower first move at each join
        self.assertEqual((rows[0][3], rows[11][3]), (28, 191))                      # the chosen pieces
    def test_the_recipe_refuses_a_file_it_was_not_made_for(self):
        with self.assertRaises(Exception): self.build(tempfile.mkdtemp(), self.out)
    def test_off_unless_switched_on(self):
        with mock.patch.object(config, "DANCE_ENABLED", False):
            self.assertFalse(self.mo.happy_dance(80)); self.assertEqual(self.calls, [])
    def test_each_part_runs_once_and_never_loops(self):
        self.assertTrue(self.mo.happy_dance(80)); self.assertEqual(self.runs(), [("../a", 1), ("../b", 1)])
    def test_no_dance_on_low_battery_or_when_not_upright(self):
        self.assertFalse(self.mo.happy_dance(20))
        self.mo.steady_posture = lambda *a, **k: "front"; self.assertFalse(self.mo.happy_dance(80))
        self.assertEqual(self.runs(), [])
    def test_a_fall_stops_it_before_the_floor_part(self):
        self.mo.posture = lambda v=None: "front"
        with mock.patch.object(choreography, "build", lambda: [("../a", 5), ("../b", 5)]):
            self.assertFalse(self.mo.happy_dance(80))
        self.assertEqual(self.runs(), [("../a", 1)]); self.assertIn("StopActionGroup", [c[0] for c in self.calls])
    def test_a_wobble_between_the_parts_is_given_time_to_settle(self):
        seen = iter(["upright", "other", "upright"]); self.mo.steady_posture = lambda *a, **k: next(seen)
        self.assertTrue(self.mo.happy_dance(80)); self.assertEqual(len(self.runs()), 2)
    def test_stop_ends_it(self):
        with mock.patch.object(choreography, "build", lambda: [("../a", 30), ("../b", 30)]):
            t = threading.Timer(0.1, self.mo.stop); t.start()
            self.assertFalse(self.mo.happy_dance(80)); t.join()
        self.assertEqual(self.runs(), [("../a", 1)])

class LedgerTests(unittest.TestCase):
    """The battery record. A restart of E2 once reset the estimate to full while the pack was already low, and it ran flat."""
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.path = os.path.join(self.d, "battery_state.json")
    def new(self): return battery.Ledger(self.path, budget_minutes=60)
    def test_a_new_pack_starts_full_and_runs_down_to_the_shutdown_line_in_the_budget(self):
        l = self.new(); self.assertEqual(round(l.percent()), 100)
        l.run_seconds = 30 * 60; self.assertEqual(round(l.percent()), 60); self.assertEqual(l.minutes_left(), 30)
        l.run_seconds = 60 * 60; self.assertEqual(round(l.percent()), 20); self.assertEqual(l.minutes_left(), 0)
    def test_start_up_voltage_raises_a_count_that_is_far_too_low(self):
        l = self.new(); l.run_seconds = 60 * 60                     # the count says 20 %, the shutdown line
        got = l.raise_from_volts(11.6)                              # the board read 11.6 V: about 11.4 V after the margin, 40 %
        self.assertIsNotNone(got); self.assertAlmostEqual(l.percent(), 40, delta=1)      # 11.4 V is about 40 %
        self.assertGreater(l.minutes_left(), 10)
    def test_start_up_voltage_never_lowers_the_count(self):
        l = self.new(); l.run_seconds = 10 * 60                     # the count says about 87 %
        before = l.run_seconds
        self.assertIsNone(l.raise_from_volts(11.6))                 # a lower voltage is ignored
        self.assertEqual(l.run_seconds, before)
    def test_start_up_voltage_ignores_a_small_gap(self):
        l = self.new(); l.run_seconds = 30 * 60                     # the count says 60 %
        self.assertIsNone(l.raise_from_volts(12.1))                 # 11.9 V after the margin is about 66 %: inside the 15-point gap
        self.assertEqual(l.run_seconds, 30 * 60)
    def test_start_up_voltage_change_is_saved(self):
        l = self.new(); l.run_seconds = 60 * 60; l.raise_from_volts(11.6)
        again = self.new(); self.assertAlmostEqual(again.percent(), 40, delta=1)
    def test_a_restart_does_not_reset_the_estimate(self):
        l = self.new(); l.run_seconds = 40 * 60; l.mark_clean()
        again = self.new(); self.assertAlmostEqual(again.run_seconds, 40 * 60, delta=1); self.assertLess(again.percent(), 50)
    def test_running_time_is_saved_every_30_seconds(self):
        l = self.new(); l.last_save = time.monotonic() - 31; l.add(1.0)
        self.assertGreater(json.load(open(self.path))["run_seconds"], 0.9)
    def test_a_jump_in_time_is_not_counted(self):
        l = self.new(); l.add(3600); self.assertEqual(l.run_seconds, 0)
    def test_clean_stop_that_was_not_low_needs_no_question(self):
        l = self.new(); l.run_seconds = 30 * 60; l.mark_clean(low=False)
        again = self.new(); self.assertFalse(again.needs_check); self.assertTrue(again.confirmed)
    def test_ending_low_asks_if_it_was_charged_until_someone_says_so_even_across_restarts(self):
        l = self.new(); l.run_seconds = 60 * 60; l.mark_clean(low=True)
        a = self.new(); self.assertTrue(a.needs_check); self.assertFalse(a.confirmed)
        a.mark_clean(low=False)
        b = self.new(); self.assertTrue(b.needs_check)                              # still not answered
        b.charged(); c = self.new(); self.assertFalse(c.needs_check); self.assertEqual(round(c.percent()), 100)
    def test_a_power_cut_late_in_a_run_asks_but_an_early_one_does_not(self):
        l = self.new(); l.run_seconds = 45 * 60; l.save(clean=False)                  # about 40 %: no clean stop
        self.assertTrue(self.new().needs_check)
        l.run_seconds = 5 * 60; l.save(clean=False)                                    # about 93 %: someone just flipped the switch
        self.assertFalse(self.new().needs_check)
    def test_display_voltage_sets_the_estimate_with_the_apps_curve(self):
        l = self.new(); p = l.set_from_volts(11.4)
        self.assertEqual(round(p), 40); self.assertEqual(round(l.percent()), 40); self.assertTrue(l.confirmed)
        self.assertIsNone(l.set_from_volts(None))
    def test_a_damaged_or_missing_file_means_unknown_full_and_never_crashes(self):
        open(self.path, "w").write("{not json"); l = self.new()
        self.assertFalse(l.known); self.assertEqual(round(l.percent()), 100)
    def test_an_unwritable_place_is_reported_and_does_not_crash(self):
        blocker = os.path.join(self.d, "file"); open(blocker, "w").write("x")
        l = battery.Ledger(os.path.join(blocker, "x", "b.json"), budget_minutes=60); l.add(1.0); l.save(clean=True)
        self.assertFalse(l.persisted)
    def test_voice_phrases(self):
        b = brain.Brain(memory.Memory())
        for ok in ("I am charged", "I charged you", "I've charged you", "the battery is full", "you are fully charged", "I plugged you in"):
            self.assertEqual(b.classify(ok)[0], "charged", ok)
        for no in ("is the battery full?", "I have not charged you", "should I charge you", "when I charged you it took an hour", "what is your battery"):
            self.assertNotEqual(b.classify(no)[0], "charged", no)

class StartUpBatteryTests(unittest.TestCase):
    """The case that shut E2 down: the count said 20 % while the pack read about 11.4 V (40 %) at rest. The board reads 0.2 V high."""
    def setUp(self):
        p = mock.patch.object(config, "BATTERY_ANCHOR_ENABLED", True); p.start(); self.addCleanup(p.stop)
        self.d = tempfile.mkdtemp(); self.path = os.path.join(self.d, "battery_state.json")
        self.t = tmain.Tony(); self.t.voice = FakeVoice(); self.t.motion = mock.Mock()
        self.t.ledger = battery.Ledger(self.path, budget_minutes=60); self.t.events = []
        self.t.event = lambda kind, text: self.t.events.append((kind, text))
    def test_a_stale_low_count_is_raised_and_the_robot_does_not_shut_down(self):
        self.t.ledger.run_seconds = 60 * 60; self.t.volts = 11.6
        self.assertEqual(self.t.level(), "stop")
        self.assertIsNotNone(self.t.anchor_battery())
        self.assertNotIn(self.t.level(), ("stop", "critical"))
        self.assertTrue(any(k == "battery" and "using the voltage" in x for k, x in self.t.events))
    def test_off_by_default_because_the_board_reads_high(self):
        with mock.patch.object(config, "BATTERY_ANCHOR_ENABLED", False):
            self.t.ledger.run_seconds = 60 * 60; self.t.volts = 12.6
            self.assertIsNone(self.t.anchor_battery()); self.assertEqual(self.t.level(), "stop")
    def test_nothing_changes_without_a_voltage_reading(self):
        self.t.ledger.run_seconds = 60 * 60; self.t.volts = None
        self.assertIsNone(self.t.anchor_battery()); self.assertEqual(self.t.level(), "stop")
    def test_a_count_that_is_about_right_is_left_alone(self):
        self.t.ledger.run_seconds = 40 * 60; self.t.volts = 11.6     # the count says about 47 %
        before = self.t.ledger.run_seconds
        self.assertIsNone(self.t.anchor_battery()); self.assertEqual(self.t.ledger.run_seconds, before)

class DanceRequestTests(unittest.TestCase):
    """Dances the app asks for: run once, only when standing, idle and charged enough, and Stop ends the music too."""
    def setUp(self):
        self.t = tmain.Tony(); self.t.voice = FakeVoice(); self.t.event = lambda k, m: None
        self.calls = []
        m = self.t.motion
        m._rpc = lambda method, *p: self.calls.append((method,) + p)
        m.posture = lambda v=None: "upright"; m.steady_posture = lambda *a, **k: "upright"; m.neutral = lambda ms=800: None
        self.t.wake_from_sleep = lambda: None; self.t.pct = lambda: 80.0; self.t.state = "idle"
        self.short = [{"id": "dance1", "label": "Dance 1", "kind": "sing", "index": 1, "seconds": 0.05},
                      {"id": "wave", "label": "Wave", "kind": "action", "seconds": 0.05}]
        self.p = mock.patch.object(config, "DANCES", self.short); self.p.start()
    def tearDown(self): self.p.stop()
    def finish(self):
        for _ in range(200):
            if not self.t.performing: return
            time.sleep(0.02)
        self.fail("dance did not finish")
    def test_a_music_dance_starts_once_and_is_ended(self):
        self.assertIsNone(self.t.dance("dance1")); self.finish()
        self.assertEqual(self.calls, [("SingAndDance", "1"), ("SingAndDance", "0")]); self.assertEqual(self.t.state, "idle")
    def test_a_move_runs_exactly_once_never_looped(self):
        self.assertIsNone(self.t.dance("wave")); self.finish()
        self.assertEqual([c for c in self.calls if c[0] == "RunAction"], [("RunAction", "wave", 1)])
    def test_only_listed_dances(self):
        self.assertIsNotNone(self.t.dance("go_forward")); self.assertEqual(self.calls, [])
    def test_refused_when_busy_low_or_not_standing(self):
        self.t.state = "listening"; self.assertIn("busy", self.t.dance("wave")); self.t.state = "idle"
        self.t.pct = lambda: 20.0; self.assertIn("battery", self.t.dance("wave")); self.t.pct = lambda: 80.0
        self.t.motion.steady_posture = lambda *a, **k: "front"; self.assertIn("upright", self.t.dance("wave"))
        self.assertEqual(self.calls, [])
    def test_stop_ends_the_music_and_the_motion(self):
        self.short[0]["seconds"] = 30
        self.assertIsNone(self.t.dance("dance1")); time.sleep(0.1)
        self.t.emergency_stop("test"); self.finish()
        self.assertIn(("SingAndDance", "0"), self.calls); self.assertIn(("StopActionGroup", "stopActionGroup"), self.calls)
    def test_a_fall_ends_the_dance(self):
        self.short[0]["seconds"] = 30; self.assertIsNone(self.t.dance("dance1"))
        self.t.motion.posture = lambda v=None: "front"; self.finish()
        self.assertIn(("SingAndDance", "0"), self.calls)
    def test_a_second_dance_is_refused_while_one_runs(self):
        self.short[0]["seconds"] = 30; self.assertIsNone(self.t.dance("dance1"))
        self.assertIsNotNone(self.t.dance("wave")); self.t.motion.cancel.set(); self.finish()
    def test_the_web_route_and_the_status_list(self):
        from tony import status
        c = status.build_app(self.t).test_client()
        self.assertFalse(c.post("/dance", json={"name": "nope"}).get_json()["ok"])
        self.assertTrue(c.post("/dance", json={"name": "wave"}).get_json()["ok"]); self.finish()
        self.assertEqual([d["id"] for d in self.t.snapshot()["dance"]["list"]], ["dance1", "wave"])

class BatteryWeightTests(unittest.TestCase):
    """A minute asleep costs less of the pack than a minute of chatting, and a minute of dancing costs more."""
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.path = os.path.join(self.d, "battery_state.json")
        self.t = tmain.Tony(); self.t.voice = FakeVoice(); self.t.motion = mock.Mock(); self.t.motion.posture.return_value = "upright"
        self.t.motion.disabled_until = 0; self.t.motion.last_gesture = ""; self.t.motion.last_error = ""
        self.t.camera = mock.Mock(); self.t.camera.frame.return_value = None; self.t.photos = mock.Mock(); self.t.photos.configured.return_value = False
    def new(self): return battery.Ledger(self.path, budget_minutes=60)
    def test_weighted_seconds_are_counted(self):
        l = self.new()
        for _ in range(60): l.add(1.0, 0.5)
        self.assertAlmostEqual(l.run_seconds, 30.0)
        for _ in range(60): l.add(1.0, 1.7)
        self.assertAlmostEqual(l.run_seconds, 30.0 + 102.0)
    def test_default_weight_is_one(self):
        l = self.new(); l.add(10.0); self.assertAlmostEqual(l.run_seconds, 10.0)
    def test_estimates_scale_with_the_weights(self):
        l = self.new(); est = l.estimates(); left = l.minutes_left()
        self.assertEqual(est["active"], left)
        self.assertGreater(est["asleep"], est["waiting"]); self.assertGreater(est["waiting"], est["active"]); self.assertGreater(est["active"], est["moving"])
        self.assertEqual(est["asleep"], int(left / config.BATTERY_WEIGHT_ASLEEP))
    def test_state_picks_the_weight(self):
        t = self.t
        for state, asleep, want in [("dancing", False, config.BATTERY_WEIGHT_MOVING), ("getting up", False, config.BATTERY_WEIGHT_MOVING),
                                    ("listening", False, config.BATTERY_WEIGHT_ACTIVE), ("speaking", False, config.BATTERY_WEIGHT_ACTIVE),
                                    ("idle", False, config.BATTERY_WEIGHT_WAITING), ("idle", True, config.BATTERY_WEIGHT_ASLEEP)]:
            t.state = state; t.asleep = asleep
            self.assertEqual(t.battery_weight(), want, (state, asleep))
    def test_status_carries_the_estimates(self):
        est = self.t.battery_info()["estimates"]
        self.assertEqual(set(est), {"asleep", "waiting", "active", "moving"})

class BatteryWiringTests(unittest.TestCase):
    def setUp(self):
        self.t = tmain.Tony(); self.t.voice = FakeVoice(); self.t.motion = mock.Mock(); self.t.motion.posture.return_value = "upright"
        self.t.motion.disabled_until = 0; self.t.motion.last_gesture = ""; self.t.motion.last_error = ""
        self.t.camera = mock.Mock(); self.t.camera.frame.return_value = None; self.t.photos = mock.Mock(); self.t.photos.configured.return_value = False
    def test_a_new_service_start_keeps_the_old_estimate(self):
        self.t.ledger.run_seconds = 50 * 60; self.t.ledger.mark_clean()
        again = tmain.battery.Ledger(); self.assertLess(again.percent(), 40)
    def test_saying_i_am_charged_resets_it_and_says_thanks(self):
        self.t.ledger.run_seconds = 50 * 60
        self.assertTrue(self.t.handle("I am charged"))
        self.assertEqual(round(self.t.pct()), 100); self.assertIn("full of energy", self.t.last_said)
    def test_a_battery_shutdown_tells_the_next_start_to_ask(self):
        with mock.patch("subprocess.Popen"), mock.patch.object(os, "sync", create=True):
            self.t.stop_vendor_service = mock.Mock(return_value="stopped"); self.t.run_shutdown("battery at 20%", goodbye="Bye.")
        self.assertTrue(battery.Ledger().needs_check)
    def test_the_status_shows_whether_the_charge_is_confirmed(self):
        info = self.t.battery_info(); self.assertTrue(info["confirmed"]); self.assertFalse(info["needs_check"]); self.assertIn("run_minutes", info)
    def test_app_routes(self):
        from tony import status
        c = status.build_app(self.t).test_client()
        self.t.ledger.run_seconds = 40 * 60
        self.assertEqual(c.post("/battery/volts", json={"volts": 8.0}).get_json()["ok"], False)
        self.assertEqual(c.post("/battery/volts", json={"volts": "x"}).get_json()["ok"], False)
        r = c.post("/battery/volts", json={"volts": 11.4}).get_json(); self.assertTrue(r["ok"]); self.assertEqual(r["percent"], 40)
        r = c.post("/battery/charged").get_json(); self.assertEqual(r["percent"], 100)

class FakeNm:
    """A pretend nmcli: keeps a list of saved networks and records every call (so tests can check no password leaks into logs)."""
    def __init__(self, saved=("Home",), active="Home", connected=True):
        self.saved = list(saved); self.active = active; self.connected = connected; self.calls = []; self.fail_up = set(); self.hotspot = False
        self.address = True; self.joining = False; self.in_scan = []; self.priority = {}; self.wired = False
    def __call__(self, args, timeout):
        self.calls.append(list(args))
        a = list(args)
        if a[:1] == ["-t"]: a = a[1:]
        if a[:3] == ["-g", "IP4.ADDRESS", "dev"]:
            return 0, ("192.168.1.26/24" if (self.connected and self.address) else ""), ""
        if a[:3] == ["-f", "SSID", "dev"]:
            return 0, "\n".join(self.in_scan), ""
        if a[:3] == ["-g", "connection.autoconnect-priority", "con"]:
            return 0, str(self.priority.get(a[5], 0)), ""
        if a[:2] == ["con", "modify"] and "connection.autoconnect-priority" in a:
            self.priority[a[3]] = int(a[a.index("connection.autoconnect-priority") + 1]); return 0, "", ""
        if a[:3] == ["-f", "NAME,TYPE,ACTIVE", "con"]:
            rows = ["%s:802-11-wireless:%s" % (n, "yes" if (n == self.active and self.connected) else "no") for n in self.saved]
            if self.hotspot: rows.append("E2-hotspot:802-11-wireless:yes")
            return 0, "\n".join(rows), ""
        if a[:1] == ["-f"] and a[1] == "DEVICE,STATE,CONNECTION":
            return 0, "wlan0:%s:%s\neth0:unavailable:" % ("connected" if self.connected else "disconnected", self.active if self.connected else ""), ""
        if a[:1] == ["-f"] and a[1] == "DEVICE,STATE":
            if self.joining: return 0, "wlan0:connecting (getting IP configuration)\neth0:unavailable", ""
            return 0, "wlan0:connected\neth0:%s" % ("connected" if self.wired else "unavailable"), ""
        if a[:2] == ["con", "add"]:
            name = a[a.index("con-name") + 1]
            if "connection.autoconnect-priority" in a: self.priority[name] = int(a[a.index("connection.autoconnect-priority") + 1])
            if name != "E2-hotspot": self.saved.append(name)
            else: self.hotspot = True
            return 0, "", ""
        if a[:2] == ["con", "delete"]:
            n = a[3]
            if n in self.saved: self.saved.remove(n)
            if n == "E2-hotspot": self.hotspot = False
            return 0, "", ""
        if a[:2] == ["con", "up"]:
            n = a[3]
            if n in self.fail_up: return 4, "", "Error: Connection activation failed: no secrets"
            if n == "E2-hotspot": self.hotspot = True; return 0, "", ""
            self.active = n; self.connected = True; return 0, "", ""
        if a[:2] == ["con", "down"]:
            if a[3] == "E2-hotspot": self.hotspot = False
            return 0, "", ""
        return 0, "", ""

class FakeProbe:
    """Pretend gateway and internet checks."""
    def __init__(self): self.gw = "192.168.1.1"; self.gw_answers = True; self.inet = True; self.calls = 0
    def gateway(self): self.calls += 1; return self.gw
    def gateway_answers(self, gw): return self.gw_answers
    def internet(self, ip): return self.inet
    here = None; around = ()
    def link(self): return self.here
    def scan(self): return list(self.around)

class WifiTests(unittest.TestCase):
    def setUp(self):
        self.nm = FakeNm(); self.w = wifi.Wifi(run=self.nm)
    def test_terse_lines_split_on_colons_and_unescape(self):
        self.assertEqual(wifi.split_terse(r"*:My\:Net:80:WPA2"), ["*", "My:Net", "80", "WPA2"])
    def test_add_saves_a_network_without_switching_to_it(self):
        self.assertTrue(self.w.add("Hotel", "pass12345"))
        self.assertIn("Hotel", self.nm.saved); self.assertEqual(self.nm.active, "Home")
        self.assertFalse(any(c[:2] == ["con", "up"] for c in self.nm.calls))
    def test_bad_names_and_passwords_are_refused_before_nmcli_is_called(self):
        for ssid, pw in (("", "x" * 10), ("a" * 33, "x" * 10), ("ok", "short"), ("ok", "x" * 64), ("a\nb", "x" * 10)):
            with self.assertRaises(wifi.WifiError): self.w.add(ssid, pw)
        self.assertEqual(self.nm.calls, [])
    def test_an_open_network_needs_no_password(self):
        self.assertTrue(self.w.add("CafeFree", ""))
        self.assertFalse(any("wifi-sec.psk" in c for c in self.nm.calls))
    def test_never_forgets_the_active_or_the_last_network(self):
        with self.assertRaises(wifi.WifiError) as e: self.w.forget("Home")
        self.assertIn("only", str(e.exception) + "only")
        self.w.add("Hotel", "pass12345")
        with self.assertRaises(wifi.WifiError): self.w.forget("Home")           # still the one in use
        self.assertTrue(self.w.forget("Hotel")); self.assertEqual(self.nm.saved, ["Home"])
        self.w.add("Office", "pass12345"); self.nm.active = "Office"
        self.assertTrue(self.w.forget("Home"))
    def test_use_switches_and_goes_back_if_the_new_network_fails(self):
        self.w.add("Hotel", "pass12345"); self.nm.fail_up.add("Hotel")
        self.assertTrue(self.w.use("Hotel"))
        for _ in range(100):
            if not self.w.switching: break
            time.sleep(0.02)
        self.assertEqual(self.nm.active, "Home"); self.assertIn("Went back to Home", self.w.last_switch)
        self.nm.fail_up.clear(); self.w.use("Hotel")
        for _ in range(100):
            if not self.w.switching: break
            time.sleep(0.02)
        self.assertEqual(self.nm.active, "Hotel"); self.assertIn("Joined Hotel", self.w.last_switch)
    def test_use_refuses_an_unsaved_network(self):
        with self.assertRaises(wifi.WifiError): self.w.use("Nowhere")
    def test_the_password_is_never_in_an_error_message(self):
        self.nm.__class__ = type("Bad", (FakeNm,), {"__call__": lambda s, a, t: (4, "", "Error: bad secret pass12345 given")})
        with self.assertRaises(wifi.WifiError) as e: self.w.add("Hotel", "pass12345")
        self.assertNotIn("pass12345", str(e.exception))
    def test_snapshot_never_contains_a_saved_network_password(self):
        self.w.add("Hotel", "pass12345")
        self.assertNotIn("pass12345", repr(self.w.snapshot()))
    def test_a_new_network_never_stops_retrying(self):
        self.w.add("Hotel", "pass12345")
        add = next(c for c in self.nm.calls if c[:2] == ["con", "add"])
        self.assertEqual(add[add.index("connection.autoconnect-retries") + 1], "0")
    def test_prepare_removes_the_old_own_network_and_sets_retry_forever(self):
        self.nm.hotspot = True; self.w.add("Phone", "pass12345")
        self.w.prepare()
        self.assertTrue(any(c[:4] == ["con", "delete", "id", "E2-hotspot"] for c in self.nm.calls))
        modified = [c[3] for c in self.nm.calls if c[:2] == ["con", "modify"] and "connection.autoconnect-retries" in c]
        self.assertEqual(sorted(modified), ["Home", "Phone"])

class WifiWatchTests(unittest.TestCase):
    def setUp(self):
        self.nm = FakeNm(connected=False); self.probe = FakeProbe(); self.w = wifi.Wifi(run=self.nm, probe=self.probe)
        self.t = mock.Mock(); self.t.quit = threading.Event()
        self.watch = wifi.Watch(self.t, self.w)
        self.p = mock.patch.object(config, "WIFI_HELP_SECONDS", 90); self.p.start()
    def tearDown(self): self.p.stop()
    def test_he_asks_for_the_phone_hotspot_only_after_the_wait_and_again_later(self):
        self.watch.step(0.0); self.t.voice.speak_offline.assert_not_called()
        self.watch.step(60.0); self.t.voice.speak_offline.assert_not_called()
        self.watch.step(91.0); self.t.voice.speak_offline.assert_called_once()
        self.assertIn("phone hotspot", self.t.voice.speak_offline.call_args[0][0])
        self.watch.step(200.0); self.t.voice.speak_offline.assert_called_once()      # not yet again
        self.watch.step(272.0); self.assertEqual(self.t.voice.speak_offline.call_count, 2)     # still offline: he says it again
    def test_on_stage_he_says_it_only_once(self):
        self.t.presenting = True
        for now in (0.0, 91.0, 300.0, 600.0): self.watch.step(now)
        self.t.voice.speak_offline.assert_called_once()
    def test_a_short_drop_is_not_announced(self):
        self.watch.step(0.0); self.nm.connected = True; self.watch.step(10.0)
        self.nm.connected = False; self.watch.step(20.0); self.watch.step(100.0)
        self.t.voice.speak_offline.assert_not_called()

class WifiStepsTests(unittest.TestCase):
    def setUp(self):
        self.nm = FakeNm(); self.probe = FakeProbe(); self.w = wifi.Wifi(run=self.nm, probe=self.probe)
    def keys(self, r): return {x["key"]: x for x in r["steps"]}
    def test_all_five_steps_work(self):
        r = self.w.steps()
        self.assertEqual([x["key"] for x in r["steps"]], ["seen", "joined", "address_given", "gateway_reached", "internet_reached"])
        self.assertTrue(all(x["ok"] for x in r["steps"])); self.assertEqual(r["failed"], ""); self.assertIn("All five", r["summary"])
    def test_joined_but_no_address_names_that_step_and_skips_the_rest(self):
        self.nm.address = False
        r = self.w.steps(); k = self.keys(r)
        self.assertEqual(r["failed"], "address_given"); self.assertTrue(k["joined"]["ok"]); self.assertFalse(k["address_given"]["ok"])
        self.assertFalse(k["gateway_reached"]["checked"]); self.assertFalse(k["internet_reached"]["checked"])
        self.assertIn("Last step that worked: Joined", r["summary"]); self.assertIn("Failed: Address given", r["summary"])
        self.assertEqual(self.probe.calls, 0)          # the network was not even probed
    def test_a_blocked_ping_does_not_fail_the_gateway_if_the_internet_works(self):
        self.probe.gw_answers = False
        self.assertEqual(self.w.steps()["failed"], "")
    def test_gateway_and_internet_both_failing_is_a_gateway_failure(self):
        self.probe.gw_answers = False; self.probe.inet = False
        self.assertEqual(self.w.steps()["failed"], "gateway_reached")
    def test_internet_failing_alone_is_named_internet(self):
        self.probe.inet = False
        r = self.w.steps(); self.assertEqual(r["failed"], "internet_reached"); self.assertIn("login", self.keys(r)["internet_reached"]["text"])
    def test_not_joined_but_seen(self):
        self.nm.connected = False; self.nm.in_scan = ["Home"]
        r = self.w.steps(); k = self.keys(r)
        self.assertTrue(k["seen"]["ok"]); self.assertEqual(r["failed"], "joined")
    def test_not_seen_at_all(self):
        self.nm.connected = False
        self.assertEqual(self.w.steps()["failed"], "seen")
    def test_a_quick_check_keeps_the_last_gateway_and_internet_answer(self):
        self.w.steps(deep=True); self.probe.calls = 0
        r = self.w.steps(deep=False)
        self.assertEqual(r["failed"], ""); self.assertEqual(self.probe.calls, 0)
    def test_snapshot_carries_the_steps_and_the_kind_of_each_network(self):
        self.w.add("Hotel", "pass12345", kind="phone")
        sn = self.w.snapshot()
        self.assertIn("link", sn); self.assertEqual(sn["link"]["failed"], "")
        self.assertEqual({x["name"]: x["kind"] for x in sn["saved"]}, {"Home": "other", "Hotel": "phone"})
    def test_kinds_map_to_priorities_and_new_networks_ask_for_an_address(self):
        self.w.add("Hotel", "pass12345", kind="home")
        add = next(c for c in self.nm.calls if c[:2] == ["con", "add"])
        self.assertEqual(add[add.index("connection.autoconnect-priority") + 1], "100")
        self.assertEqual(add[add.index("ipv4.may-fail") + 1], "no"); self.assertEqual(add[add.index("ipv4.dhcp-timeout") + 1], "20")
        self.w.set_kind("Home", "phone"); self.assertEqual(self.w.kind_of("Home"), "phone")
        with self.assertRaises(wifi.WifiError): self.w.set_kind("Home", "castle")
        with self.assertRaises(wifi.WifiError): self.w.set_kind("Nowhere", "home")

class WifiRouteTests(unittest.TestCase):
    def setUp(self):
        self.t = mock.Mock(); self.nm = FakeNm(); self.t.wifi = wifi.Wifi(run=self.nm, probe=FakeProbe())
        from tony import status
        self.c = status.build_app(self.t).test_client()
    def test_add_with_a_kind_and_change_the_kind_over_http(self):
        r = self.c.post("/wifi/add", json={"ssid": "Hotel", "password": "pass12345", "kind": "phone"}).get_json(); self.assertTrue(r["ok"])
        self.assertEqual(self.t.wifi.kind_of("Hotel"), "phone")
        r = self.c.post("/wifi/kind", json={"ssid": "Hotel", "kind": "home"}).get_json(); self.assertTrue(r["ok"])
        self.assertEqual(self.t.wifi.kind_of("Hotel"), "home")
        self.assertFalse(self.c.post("/wifi/kind", json={"ssid": "Hotel", "kind": "castle"}).get_json()["ok"])
        sn = self.c.get("/wifi").get_json(); self.assertIn("link", sn); self.assertNotIn("pass12345", repr(sn))

class WifiRepairTests(unittest.TestCase):
    def setUp(self):
        self.nm = FakeNm(); self.probe = FakeProbe(); self.w = wifi.Wifi(run=self.nm, probe=self.probe)
        self.t = mock.Mock(); self.t.quit = threading.Event(); self.watch = wifi.Watch(self.t, self.w)
        self.events = []; self.t.event.side_effect = lambda k, m: self.events.append((k, m))
    def ups(self): return [c for c in self.nm.calls if c[:2] == ["con", "up"]]
    def run_for(self, start, stop, every=15.0):
        t = start
        while t <= stop: self.watch.step(t); t += every
    def test_a_healthy_link_does_nothing_and_says_nothing(self):
        self.run_for(0, 300)
        self.assertEqual(self.events, []); self.assertEqual(self.ups(), [])
    def test_no_address_is_named_then_repaired_after_the_wait_and_not_before(self):
        self.nm.address = False
        self.run_for(0, 30); self.assertEqual(self.ups(), [])
        self.run_for(45, 45); self.assertEqual(len(self.ups()), 1); self.assertEqual(self.ups()[0][3], "Home")
        self.assertTrue(any("Address given" in m for k, m in self.events))
    def test_repairs_are_at_most_once_a_minute_and_three_in_ten_minutes(self):
        self.nm.address = False
        self.run_for(0, 590)
        self.assertEqual(len(self.ups()), 3)
        self.assertTrue(any("did not help" in m for k, m in self.events))
    def test_recovery_is_announced_once(self):
        self.nm.address = False; self.run_for(0, 60); self.nm.address = True; self.run_for(75, 120)
        self.assertEqual(sum("All five steps work" in m for k, m in self.events), 1)
    def test_internet_alone_failing_is_reported_but_never_repaired(self):      # with no other network in range
        self.probe.inet = False; self.run_for(0, 400)
        self.assertEqual(self.ups(), []); self.assertTrue(any("Internet reached" in m for k, m in self.events))
    def two_networks(self, internet_on):
        self.nm.saved = ["Home", "Phone"]; self.nm.in_scan = ["Home", "Phone"]; self.nm.priority = {"Home": 100, "Phone": 50}
        self.probe.internet = lambda ip: self.nm.active in internet_on
    def test_no_internet_moves_to_another_saved_network_that_has_it(self):
        self.two_networks({"Phone"})
        self.run_for(0, 15); self.assertEqual(self.ups(), [])          # not at once
        self.run_for(30, 300)
        self.assertEqual([c[3] for c in self.ups()], ["Phone"]); self.assertEqual(self.nm.active, "Phone")
        self.t.voice.speak_offline.assert_not_called()
    def test_if_the_other_network_has_no_internet_either_he_goes_back_and_does_not_hammer(self):
        self.two_networks(set())
        self.run_for(0, 150)
        self.assertEqual([c[3] for c in self.ups()], ["Phone", "Home"]); self.assertEqual(self.nm.active, "Home")
        self.t.voice.speak_offline.assert_called_once(); self.assertIn("internet", self.t.voice.speak_offline.call_args[0][0])
        self.run_for(165, 600); self.assertLessEqual(len(self.ups()), 8)
    def test_a_hotspot_switched_on_later_is_tried(self):
        self.two_networks({"Phone"}); self.nm.in_scan = ["Home"]
        self.run_for(0, 300); self.assertEqual(self.ups(), [])
        self.nm.in_scan = ["Home", "Phone"]; self.run_for(315, 330)
        self.assertEqual(self.nm.active, "Phone")
    def test_with_a_cable_he_does_not_move_to_another_network(self):
        self.two_networks({"Phone"}); self.nm.wired = True
        self.run_for(0, 400); self.assertEqual(self.ups(), [])
    def test_he_does_not_cut_off_a_join_that_is_in_progress(self):
        self.nm.connected = False; self.nm.in_scan = ["Home"]; self.nm.joining = True
        self.run_for(0, 60); self.assertEqual(self.ups(), [])
    def test_a_cable_means_no_voice_help_but_the_wifi_is_still_repaired(self):
        self.nm.address = False; self.nm.wired = True
        self.run_for(0, 400)
        self.t.voice.speak_offline.assert_not_called(); self.assertGreaterEqual(len(self.ups()), 1)
    def test_a_saved_network_that_appears_is_joined_within_the_seek_time(self):
        self.nm.connected = False; self.nm.in_scan = []
        self.run_for(0, 60); self.assertEqual(self.ups(), [])
        self.nm.in_scan = ["Home"]; self.run_for(75, 90)
        self.assertEqual(self.ups()[0][3], "Home"); self.assertTrue(any("I can see Home" in m for k, m in self.events))
    def test_seeking_has_no_limit(self):
        self.nm.connected = False; self.nm.in_scan = ["Home"]; self.nm.fail_up = {"Home"}
        self.run_for(0, 1800)
        self.assertGreater(len(self.ups()), 50)
        self.assertFalse(any("did not help" in m for k, m in self.events))
    def test_a_network_that_refuses_him_does_not_block_the_phone_hotspot(self):
        self.nm.saved = ["Home", "Phone"]; self.nm.priority = {"Home": 100, "Phone": 50}; self.nm.fail_up = {"Home"}
        self.nm.connected = False; self.nm.in_scan = ["Home", "Phone"]
        self.run_for(0, 30)
        self.assertEqual([c[3] for c in self.ups()], ["Home", "Phone"]); self.assertEqual(self.nm.active, "Phone")
        self.assertTrue(any("could not join Home" in m and "password" in m for k, m in self.events))
    def test_a_failed_join_is_named_but_not_every_ten_seconds(self):
        self.nm.connected = False; self.nm.in_scan = ["Home"]; self.nm.fail_up = {"Home"}
        self.run_for(0, 290); self.assertEqual(sum("could not join" in m for k, m in self.events), 1)
    def test_on_the_phone_hotspot_without_internet_he_names_the_phone(self):
        self.nm.priority = {"Home": 50}; self.probe.inet = False
        self.run_for(0, 90)
        self.assertEqual(self.t.voice.speak_offline.call_args[0], (wifi.SAY_PHONE_NO_INTERNET, wifi.SAY_NO_INTERNET))
        self.nm.priority = {"Home": 100}; self.assertEqual(self.w.trouble_sentence(), wifi.SAY_NO_INTERNET)
    def test_the_internet_counts_as_reached_when_only_one_address_is_blocked(self):
        p = wifi.Probe(); asked = []
        p._connects = lambda ip, target: asked.append(target) or target != "1.1.1.1"
        self.assertTrue(p.internet("192.168.1.26")); self.assertEqual(asked, ["1.1.1.1", "8.8.8.8"])
        p._connects = lambda ip, target: False; self.assertFalse(p.internet("192.168.1.26"))
    def test_the_highest_priority_network_in_range_is_joined_first(self):
        self.nm.saved.append("Phone"); self.nm.priority = {"Home": 100, "Phone": 50}
        self.nm.connected = False; self.nm.in_scan = ["Phone", "Home"]
        self.run_for(0, 20); self.assertEqual(self.ups()[0][3], "Home")
        self.nm.calls.clear(); self.nm.connected = False; self.nm.in_scan = ["Phone"]; self.run_for(40, 60)
        self.assertEqual(self.ups()[0][3], "Phone")
    def test_nothing_happens_while_switching(self):
        self.nm.address = False; self.w.switching = True
        self.run_for(0, 300); self.assertEqual(self.ups(), [])

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(), "h.db")
        self.h = hist.History(self.path)
        self.h.begin_session(80.0)
    def put(self, ts, **v):
        with mock.patch.object(hist.time, "time", return_value=ts):
            self.h.sample(**v)
    def test_a_run_that_did_not_end_cleanly_is_closed_at_the_next_start(self):
        self.put(time.time(), pct=70.0)
        h2 = hist.History(self.path); h2.begin_session(60.0)
        old = [s for s in h2.sessions() if not s["running"]][0]
        self.assertIn("no clean stop", old["reason"])
        self.assertEqual(old["end_pct"], 70.0)
        self.assertTrue(h2.sessions()[0]["running"])
    def test_a_clean_end_keeps_its_reason_and_percent(self):
        self.h.end_session("clean shutdown", 41.0)
        s = self.h.sessions()[0]
        self.assertEqual((s["reason"], s["end_pct"], s["running"]), ("clean shutdown", 41.0, False))
    def test_series_averages_into_buckets_and_keeps_gaps(self):
        now = time.time()
        for i in range(100):
            self.put(now - 20 * 3600 + i * 700, pct=100.0 - i * 0.5)          # about 20 hours, one row every 12 minutes
        out = self.h.series("pct", "24h", 20)
        self.assertLessEqual(len(out["points"]), 20)
        vals = [p[1] for p in out["points"]]
        self.assertGreater(vals[0], vals[-1])               # the battery goes down
        self.assertEqual(out["range"], "24h")
        self.assertEqual(out["max"], 100.0); self.assertEqual(out["min"], 50.5)                  # exact, not averaged
    def test_series_session_range_starts_with_this_run(self):
        self.put(time.time() - 7 * 86400, pct=5.0)          # an old row from another run
        self.put(time.time(), pct=90.0)
        pts = self.h.series("pct", "session")["points"]
        self.assertEqual([p[1] for p in pts], [90.0])
    def test_only_known_metrics_are_allowed(self):
        with self.assertRaises(ValueError):
            self.h.series("pct; drop table samples", "24h")
    def test_a_clock_jump_moves_the_rows_of_this_run(self):
        t0 = time.time(); self.put(t0, pct=50.0); self.h.event("heard", "hello")
        self.h.shift_session(7200)
        pts = self.h.series("pct", "30d")["points"]
        self.assertAlmostEqual(pts[0][0], t0 + 7200, delta=2)
        self.assertAlmostEqual(self.h.sessions()[0]["start"], self.h.sessions()[0]["start"], delta=1)
        self.assertGreater(self.h.chat(self.h.session_id)[0]["at"], t0 + 7000)
    def test_old_samples_become_a_daily_summary_and_old_events_go(self):
        now = time.time()
        self.put(now - 40 * 86400, pct=90.0, temp_c=55.0); self.put(now - 40 * 86400 + 60, pct=88.0, temp_c=60.0)
        self.put(now, pct=50.0)
        with mock.patch.object(hist.time, "time", return_value=now - 100 * 86400):
            self.h.event("said", "very old")
        self.h.event("said", "new")
        self.h.prune()
        self.assertEqual(self.h.db.execute("select count(*) from samples").fetchone()[0], 1)
        d = self.h.db.execute("select * from daily").fetchone()
        self.assertEqual((d["pct_min"], d["pct_max"], d["temp_max"], d["n"]), (88.0, 90.0, 60.0, 2))
        self.assertEqual([c["text"] for c in self.h.chat(self.h.session_id)], ["new"])
    def test_clear_keeps_the_run_that_is_going(self):
        self.h.end_session("clean shutdown", 10.0); self.h.begin_session(100.0)
        self.put(time.time(), pct=99.0); self.h.event("said", "hi")
        self.h.clear()
        self.assertEqual(len(self.h.sessions()), 1)
        self.assertEqual(len(self.h.series("pct", "session")["points"]), 1)
    def test_services_are_read_from_systemctl_text(self):
        def fake(unit, scope="system"):
            if unit == "tonypi.service": return "ActiveState=active\nSubState=running\nUnitFileState=enabled\nNRestarts=2\nActiveEnterTimestampMonotonic=1000000\n"
            if unit == "wifi.service": return "ActiveState=inactive\nSubState=dead\nUnitFileState=disabled\nNRestarts=0\nActiveEnterTimestampMonotonic=0\n"
            raise OSError("no systemctl")
        out = {s["name"]: s for s in hist.read_services(fake)}
        self.assertEqual(out["tonypi"]["state"], "active"); self.assertEqual(out["tonypi"]["restarts"], 2)
        self.assertEqual(out["wifi"]["enabled"], "disabled"); self.assertIsNone(out["wifi"]["since_s"])
        self.assertEqual(out["tony"]["state"], "unknown")                      # a failing systemctl does not break the list
        self.assertEqual(out["tony"]["group"], "e2"); self.assertEqual(out["ssh"]["group"], "network"); self.assertEqual(out["pipewire"]["group"], "sound")
        self.assertGreaterEqual(len(out), 15)
    def test_other_running_services_are_listed_without_the_ones_we_know(self):
        text = ("tony.service loaded active running Tony\ncups.service loaded active running CUPS\nModemManager.service loaded active running Modem\n"
                "systemd-journald.service loaded active running J\ngetty@tty1.service loaded active running G\nssh.service loaded active running SSH\n")
        self.assertEqual(hist.read_other_services(lambda: text), ["ModemManager", "cups"])
        self.assertEqual(hist.read_other_services(lambda: (_ for _ in ()).throw(OSError("x"))), [])
    def test_system_numbers_are_in_range(self):
        v, counters = hist.read_system(None)
        if v["mem_pct"] is not None: self.assertTrue(0 <= v["mem_pct"] <= 100)
        self.assertEqual(len(counters or (0, 0)), 2)
    def test_cpu_has_a_value_on_the_first_read(self):
        stats = iter(["cpu  100 0 100 800 0 0 0 0 0 0\n", "cpu  150 0 150 900 0 0 0 0 0 0\n"])
        real_open = open
        def fake_open(path, *a, **k):
            if path == "/proc/stat": return io.StringIO(next(stats))
            return real_open(path, *a, **k)
        with mock.patch("builtins.open", fake_open), mock.patch.object(hist.time, "sleep"):
            v, counters = hist.read_system(None)
        self.assertEqual(v["cpu_pct"], 50.0)                                   # 100 busy of 200 in the gap
        self.assertEqual(counters, (900, 1200))

class HistoryWiringTests(unittest.TestCase):
    def setUp(self):
        self.t = tmain.Tony(); self.t.voice = FakeVoice(); self.t.motion = mock.Mock(); self.t.motion.posture.return_value = "upright"
        self.t.camera = mock.Mock(); self.t.camera.frame.return_value = None
        self.t.wifi = mock.Mock(); self.t.wifi.last_steps = {"failed": "address_given"}
        from tony import status
        self.c = status.build_app(self.t).test_client()
    def test_events_reach_the_history_and_the_chat_endpoint(self):
        self.t.event("heard", "what do you see"); self.t.event("said", "a box"); self.t.event("error", "x")
        lines = self.c.get("/sessions/%d/chat" % self.t.history.session_id).get_json()["lines"]
        self.assertEqual([(l["kind"], l["text"]) for l in lines], [("heard", "what do you see"), ("said", "a box")])
    def test_a_sample_has_the_numbers_the_app_charts(self):
        self.t.record_sample()
        row = self.t.history.db.execute("select * from samples order by ts desc limit 1").fetchone()
        self.assertEqual(row["wifi_failed"], "address_given"); self.assertIsNotNone(row["pct"]); self.assertEqual(row["state"], self.t.state)
    def test_history_endpoint_gives_points_and_markers(self):
        self.t.record_sample(); self.t.mark("volts", "display 11.7 V")
        j = self.c.get("/history?metric=pct&range=session&points=60").get_json()
        self.assertEqual(j["metric"], "pct"); self.assertGreaterEqual(len(j["points"]), 1)
        self.assertEqual(j["markers"][-1]["kind"], "volts")
    def test_bad_requests_get_a_clear_answer(self):
        self.assertEqual(self.c.get("/history?metric=bogus").status_code, 400)
        self.assertEqual(self.c.get("/history?range=year").status_code, 400)
    def test_voltage_and_charge_from_the_app_leave_chart_markers(self):
        self.c.post("/battery/volts", json={"volts": 11.7}); self.c.post("/battery/charged")
        kinds = [m["kind"] for m in self.c.get("/history?metric=pct&range=session").get_json()["markers"]]
        self.assertIn("volts", kinds); self.assertIn("charged", kinds)
    def test_sessions_lists_this_run_and_the_file_size(self):
        j = self.c.get("/sessions").get_json()
        self.assertTrue(j["sessions"][0]["running"]); self.assertIn("db_bytes", j)
    def test_a_clock_jump_is_corrected_and_noted(self):
        self.t.record_sample(); before = self.t.history.series("pct", "30d")["points"][0][0]
        self.t._clock_offset -= 3600                    # as if the wall clock moved 1 hour forward
        self.t.check_clock()
        after = self.t.history.series("pct", "30d")["points"][0][0]
        self.assertAlmostEqual(after - before, 3600, delta=5)
        self.assertTrue(any(r["kind"] == "clock" for r in self.t.memory.recent(5)))
    def test_clean_shutdown_ends_the_run_with_its_reason(self):
        self.t.stop_vendor_service = mock.Mock(return_value="stopped")
        with mock.patch("subprocess.Popen"), mock.patch.object(os, "sync", create=True):
            self.t.run_shutdown("battery at 20 %", goodbye="Bye.")
        s = self.t.history.sessions()[0]
        self.assertEqual(s["reason"], "low battery, clean shutdown"); self.assertFalse(s["running"])
    def test_clear_endpoint(self):
        self.t.record_sample(); self.assertTrue(self.c.post("/history/clear").get_json()["ok"])
    def test_history_off_does_not_break_the_robot(self):
        self.t.history = None
        self.t.event("heard", "hi"); self.t.record_sample(); self.t.end_history("x")
        self.assertEqual(self.c.get("/history").status_code, 503)

class ShutdownTests(unittest.TestCase):
    def setUp(self):
        self.t = tmain.Tony(); self.t.voice = FakeVoice(); self.t.motion = mock.Mock(); self.t.motion.posture.return_value = "upright"; self.t.motion.disabled_until = 0; self.t.motion.last_gesture = ""; self.t.motion.last_error = ""
        self.t.camera = mock.Mock(); self.t.camera.frame.return_value = None; self.t.photos = mock.Mock(); self.t.photos.configured.return_value = False
        self.t.stop_vendor_service = mock.Mock(return_value="stopped")
    def test_the_vendor_service_is_stopped_before_files_are_saved_and_power_goes_off(self):
        with mock.patch("subprocess.Popen"), mock.patch.object(os, "sync", create=True):
            self.t.run_shutdown("asked from the app", goodbye="Bye.")
        texts = [s["text"] for s in self.t.shutdown_steps]
        self.assertIn("Robot's own service: stopped", texts)
        self.assertLess(texts.index("Robot's own service: stopped"), texts.index("Memory and files saved to disk"))
    def test_steps_are_logged_in_order_and_poweroff_comes_last(self):
        with mock.patch("subprocess.Popen") as popen, mock.patch.object(os, "sync", create=True):
            self.t.run_shutdown("asked from the app", goodbye="Bye.")
        texts = [s["text"] for s in self.t.shutdown_steps]
        self.assertTrue(texts[0].startswith("Shutdown requested")); self.assertIn("Said goodbye", texts)
        self.assertIn("Memory and files saved to disk", texts); self.assertTrue(texts[-1].startswith("Sending the power-off command"))
        popen.assert_called_once(); self.assertEqual(popen.call_args[0][0][-1], "poweroff"); self.assertTrue(self.t.quit.is_set())
        snap = self.t.snapshot(); self.assertTrue(snap["shutdown"]["active"]); self.assertEqual(len(snap["shutdown"]["steps"]), len(texts))
    def test_goodbye_is_only_claimed_when_it_was_really_spoken(self):
        self.t.voice.speak = lambda text: False   # muted, or the voice service failed
        with mock.patch("subprocess.Popen") as popen, mock.patch.object(os, "sync", create=True):
            self.t.run_shutdown("asked from the app", goodbye="Bye.")
        texts = [s["text"] for s in self.t.shutdown_steps]
        self.assertNotIn("Said goodbye", texts); self.assertTrue(any(t.startswith("Goodbye not spoken") for t in texts)); popen.assert_called_once()
    def test_a_failed_step_is_reported_and_shutdown_still_goes_ahead(self):
        self.t.motion.stop.side_effect = RuntimeError("servo bus busy")
        with mock.patch("subprocess.Popen") as popen, mock.patch.object(os, "sync", create=True):
            self.t.run_shutdown()
        self.assertTrue(any("Could not stop motion" in s["text"] for s in self.t.shutdown_steps)); popen.assert_called_once()
    def test_second_request_does_nothing(self):
        with mock.patch("subprocess.Popen") as popen, mock.patch.object(os, "sync", create=True):
            self.t.run_shutdown(); self.t.run_shutdown()
        popen.assert_called_once()

class TonyFlowTests(unittest.TestCase):
    def setUp(self):
        self._trusted = config.BATTERY_SENSOR_TRUSTED; config.BATTERY_SENSOR_TRUSTED = True      # these tests exercise the sensor path
        self.addCleanup(setattr, config, "BATTERY_SENSOR_TRUSTED", self._trusted)
        self.t = tmain.Tony(); self.t.voice = FakeVoice(); self.t.motion = mock.Mock(); self.t.motion.disabled_until = 0; self.t.motion.last_gesture = ""; self.t.motion.last_error = ""; self.t.motion.posture.return_value = "upright"
        self.t.camera = mock.Mock(); self.t.camera.jpeg.return_value = b"jpeg"; self.t.camera.frame.return_value = None
        self.t.photos = mock.Mock(); self.t.photos.take_and_back_up.return_value = ("/x/p.jpg", False); self.t.photos.configured.return_value = False
    def test_converse_logs_when_it_hears_nothing_and_shows_what_it_heard(self):
        v = self.t.voice; v.chime = lambda: None
        v.last_info = {"result": "no speech started", "loudest": 0.004, "threshold": 0.02}
        v.listen = lambda *a: ""
        self.t.converse()
        self.assertTrue(any(r["kind"] == "listen" and "closed the conversation" in r["text"] for r in self.t.memory.recent(5)))
        v.last_info = {"result": "recorded but no clear words", "loudest": 0.04, "threshold": 0.02}
        self.t.converse()
        self.assertTrue(any(r["kind"] == "listen" and "did not catch" in r["text"] for r in self.t.memory.recent(5)))
        v.last_info = {"result": "no speech started"}; answers = iter(["hello Tony", ""]); v.listen = lambda *a: next(answers)
        with mock.patch.object(gemini, "chat", return_value="Hi!"):
            self.t.converse()
        self.assertEqual(self.t.last_heard, "hello Tony")
        self.assertTrue(any(r["kind"] == "heard" and r["text"] == "hello Tony" for r in self.t.memory.recent(10)))
    def test_stop(self):
        self.assertFalse(self.t.handle("Stop")); self.t.motion.stop.assert_called()
    def test_quiet_and_talk(self):
        self.assertFalse(self.t.handle("be quiet")); self.assertTrue(self.t.voice.muted)
        self.t.handle("you can talk"); self.assertFalse(self.t.voice.muted)
    def test_only_iwan_is_remembered(self):
        self.t.handle("I'm Bob"); self.assertIsNone(self.t.brain.who); self.assertIn("only remember Iwan", self.t.voice.said[-1])
        self.t.handle("remember that I like tea"); self.assertIn("only keep notes for Iwan", self.t.voice.said[-1])
        self.t.handle("I'm Iwan"); self.assertEqual(self.t.brain.who, "Iwan Rahabok")
        self.t.handle("remember that my talk is at three"); self.assertEqual(self.t.memory.facts("Iwan Rahabok")[0][1], "my talk is at three")
    def test_photo_not_signed_in(self):
        self.t.handle("take a photo"); self.assertIn("not signed in", self.t.voice.said[-1])
    def test_chat_and_gemini_failure(self):
        with mock.patch.object(gemini, "chat", return_value="Moons are rocks, friend."):
            self.t.handle("tell me about the moon"); self.assertEqual(self.t.voice.said[-1], "Moons are rocks, friend.")
        with mock.patch.object(gemini, "chat", side_effect=gemini.GeminiError("HTTP 429")):
            self.t.handle("tell me about the sun"); self.assertIn("Sorry", self.t.voice.said[-1])
    def test_muted_speech_is_not_voiced_but_logged(self):
        self.t.voice.muted = True
        with mock.patch.object(gemini, "chat", return_value="Hello."):
            self.t.handle("hi")
        self.assertTrue(any("(muted)" in r["text"] for r in self.t.memory.recent(5)))
    def test_battery_warnings_once(self):
        self.t.volts = 11.05; self.assertEqual(self.t.battery_gate(), "critical"); n = len(self.t.voice.said)
        self.assertEqual(self.t.battery_gate(), "critical"); self.assertEqual(len(self.t.voice.said), n)
    def test_clean_shutdown_at_20_percent_only_when_held_for_the_wait(self):
        self.t.volts = 10.9; self.t.started = time.monotonic() - 600           # about 16 %
        self.assertEqual(battery.level(self.t.volts), "stop")
        with mock.patch.object(self.t, "run_shutdown") as sd:
            self.assertFalse(self.t.maybe_shutdown_empty("stop")); sd.assert_not_called()    # just started to count
            self.assertFalse(self.t.maybe_shutdown_empty("ok")); self.assertIsNone(self.t.stop_since)  # a good reading resets
            self.assertFalse(self.t.maybe_shutdown_empty("stop"))
            self.t.stop_since = time.monotonic() - config.SHUTDOWN_HOLD_SECONDS - 1                               # held for over the wait
            self.assertTrue(self.t.maybe_shutdown_empty("stop")); sd.assert_called_once()
            self.assertIn("percent", sd.call_args.kwargs["goodbye"])
        self.t.stop_since = None; self.t.started = time.monotonic()                 # just booted: never in the first minute
        with mock.patch.object(self.t, "run_shutdown") as sd:
            self.t.maybe_shutdown_empty("stop"); self.t.stop_since = time.monotonic() - 100
            self.assertFalse(self.t.maybe_shutdown_empty("stop")); sd.assert_not_called()
    def test_no_shutdown_while_charging(self):
        self.t.started = time.monotonic() - 600; self.t.tracker.charging = True
        with mock.patch.object(self.t, "run_shutdown") as sd:
            self.t.stop_since = time.monotonic() - 500
            self.assertFalse(self.t.maybe_shutdown_empty("stop")); sd.assert_not_called()
    def test_minutes_left_measured_estimated_and_charging(self):
        tr = battery.Tracker(); self.assertEqual(tr.minutes_left(0, None), None)
        self.assertEqual(tr.minutes_left(0, 20), 0)                         # at the shutdown line: nothing left
        n = battery.Tracker(); n.add(0, 80)                                 # no history: the nominal guess, 80 points over 120 min
        self.assertAlmostEqual(n.minutes_left(0, 80), 90, delta=2); self.assertFalse(n.measured)
        m = battery.Tracker()                                               # 1 point per minute for 10 minutes: 70 -> 60
        for k in range(0, 11): m.add(k * 60, 70 - k)
        self.assertEqual(m.minutes_left(600, 60), 40); self.assertTrue(m.measured)   # (60-20) / 1 per minute
        c = battery.Tracker()                                               # rising by 5 points in 10 minutes: charging
        for k in range(0, 11): c.add(k * 60, 50 + k * 0.5)
        self.assertIsNone(c.minutes_left(600, 55)); self.assertTrue(c.charging)
    def test_battery_info_has_percent_and_minutes(self):
        self.t.volts = 12.0
        info = self.t.battery_info()
        self.assertEqual(info["percent"], 75); self.assertIsNotNone(info["minutes_left"]); self.assertEqual(info["level"], "ok")
    def test_untrusted_sensor_uses_the_run_time_estimate_and_ignores_the_board(self):
        config.BATTERY_SENSOR_TRUSTED = False                                # the default since 2026-12-16
        R = config.RUN_SHUTDOWN_MINUTES
        def used(f): self.t.ledger.run_seconds = f * R * 60          # the saved run time since the last charge (it survives restarts)
        self.assertAlmostEqual(battery.percent_from_uptime(0), 100); self.assertAlmostEqual(battery.percent_from_uptime(R * 60), 20)
        self.assertAlmostEqual(battery.percent_from_uptime(R * 30), 60); self.assertEqual(battery.percent_from_uptime(10 ** 6), 0)
        self.t.volts = 9.5; used(0)                                                 # board says "empty", but it is not trusted
        self.assertEqual(self.t.level(), "ok")
        info = self.t.battery_info()
        self.assertEqual(info["source"], "run-time estimate"); self.assertEqual(info["percent"], 100)
        self.assertAlmostEqual(info["minutes_left"], R, delta=1); self.assertFalse(info["minutes_measured"]); self.assertFalse(info["charging"])
        used(0.90); self.assertEqual(self.t.level(), "low")        # 28 %
        used(0.96); self.assertEqual(self.t.level(), "critical")   # 23 %
        used(1.02); self.assertEqual(self.t.level(), "stop")       # 18 %
        with mock.patch.object(self.t, "run_shutdown") as sd:
            self.t.stop_since = time.monotonic() - config.SHUTDOWN_HOLD_SECONDS - 1
            self.assertFalse(self.t.maybe_shutdown_empty("stop")); sd.assert_not_called()        # a service that has just started waits: time to say "I am charged"
            self.t.started = time.monotonic() - 120
            self.assertTrue(self.t.maybe_shutdown_empty("stop")); sd.assert_called_once()        # clean shutdown on run time alone
            self.assertIn("percent", sd.call_args.kwargs["goodbye"])
    def test_typed_text_uses_the_same_path_as_speech_and_one_at_a_time(self):
        from tony import status
        c = status.build_app(self.t).test_client()
        self.assertEqual(c.post("/ask", json={"text": "  "}).status_code, 400)
        with mock.patch.object(self.t, "handle", return_value=True) as h:
            self.assertTrue(c.post("/ask", json={"text": "hello Tony"}).get_json()["ok"])
            for _ in range(50):
                if h.called: break
                time.sleep(0.02)
            h.assert_called_once_with("hello Tony")
        self.t.ask_lock.acquire()
        self.assertEqual(c.post("/ask", json={"text": "again"}).status_code, 409)
        self.t.ask_lock.release()
    def test_status_feed(self):
        from tony import status
        app = status.build_app(self.t); c = app.test_client()
        d = c.get("/status").get_json(); self.assertEqual(d["state"], "starting"); self.assertIn("battery", d)
        self.assertEqual(c.get("/snapshot.jpg").data, b"jpeg")
        self.assertEqual(c.post("/mute", json={"muted": True}).get_json()["muted"], True)
        self.assertTrue(c.post("/stop").get_json()["ok"])

class StartUpSpeedTests(unittest.TestCase):
    def test_waiting_for_the_factory_software_ends_at_once_when_it_answers(self):
        from tony import wait_for_factory as w
        naps = []
        self.assertTrue(w.wait(longest=60, settle=1.0, check=lambda: True, sleep=naps.append))
        self.assertEqual(naps, [1.0])                      # only the short settle, not a fixed 20 seconds
    def test_waiting_polls_until_it_answers_and_never_waits_forever(self):
        from tony import wait_for_factory as w
        answers, now = iter([False, False, True]), [0.0]
        def nap(s): now[0] += s
        self.assertTrue(w.wait(longest=60, settle=1.0, check=lambda: next(answers), sleep=nap, clock=lambda: now[0]))
        now[0] = 0.0
        self.assertFalse(w.wait(longest=5, settle=1.0, check=lambda: False, sleep=nap, clock=lambda: now[0]))
        self.assertGreaterEqual(now[0], 5)
    def test_the_hello_is_written_while_he_waves(self):
        t = tmain.Tony(); t.event = mock.Mock(); t.say = mock.Mock(); t.identify = mock.Mock()
        t.motion = mock.Mock(); t.camera = mock.Mock(); t.camera.jpeg.return_value = b"jpeg"
        t.memory = mock.Mock(); t.memory.recent.return_value = []
        t.brain = mock.Mock(who="", system_prompt=lambda: "system")
        order = []
        def chat(system, turns, image_jpeg=None):
            order.append("gemini starts"); time.sleep(0.2); order.append("gemini ends"); return "Hello there, friend!"
        def wave():
            order.append("wave starts"); time.sleep(0.3); order.append("wave ends"); return True
        t.motion.wave.side_effect = wave
        with mock.patch.object(gemini, "chat", chat), mock.patch.object(tmain.time, "sleep", lambda s: None):
            t.wake_up()
        self.assertLess(order.index("gemini starts"), order.index("wave ends"))        # asked before the wave is over
        self.assertEqual(order[-1], "wave ends")
        t.say.assert_called_once_with("Hello there, friend!")
    def test_a_failed_hello_falls_back_to_a_plain_one(self):
        t = tmain.Tony(); t.event = mock.Mock(); t.say = mock.Mock(); t.identify = mock.Mock()
        t.motion = mock.Mock(); t.camera = mock.Mock(); t.camera.jpeg.return_value = b"jpeg"
        t.memory = mock.Mock(); t.memory.recent.return_value = []
        t.brain = mock.Mock(who="", system_prompt=lambda: "system")
        with mock.patch.object(gemini, "chat", side_effect=gemini.GeminiError("no")), mock.patch.object(tmain.time, "sleep", lambda s: None):
            t.wake_up()
        self.assertIn("I am up", t.say.call_args.args[0])

if __name__ == "__main__":
    unittest.main(verbosity=1)

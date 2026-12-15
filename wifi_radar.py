"""
wifi_radar.py - start WiFi Radar.

    python wifi_radar.py                     real ESP32 (finds it on the hotspot)
    python wifi_radar.py --sim               simulator, no hardware needed
    python wifi_radar.py --sim --scenario still      one situation (empty/walk/still/loss/intruder/classroom)
    python wifi_radar.py --demo              short timers for the class demo (30 s instead of 5 min)
    python wifi_radar.py --host 192.168.43.57        use this board IP
    python wifi_radar.py --record walking --duration 60   record labelled data for the classifier
    python wifi_radar.py --env classroom     use a room trained with train_environment.py
    python wifi_radar.py --no-gui            text only (no window)

Keys in the window: a arm/disarm, s snapshot, t Telegram test, c recalibrate, m fake walk (sim), q quit.
"""

import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)                      # logs/, snapshots/ ... always go into the project folder
sys.path.insert(0, HERE)

from portable import activate_hint, fix_console  # noqa: E402  (standard library only)

try:
    import config
    import environments as envs
    from activity_classifier import ActivityClassifier
    from decision_engine import DecisionEngine
    from radar_app import RadarApp
    from session_logger import SessionLogger
    from simulator import SCENARIOS, SimSource
    from telegram_alert import TelegramNotifier
except ImportError as e:
    sys.exit(f"Missing Python package ({e.name}). Run the setup once (SETUP_WINDOWS.bat or ./setup_linux.sh),\n"
             f"then start the app with the launcher (START_WINDOWS.bat / ./start_linux.sh), or first run:\n"
             f"    {activate_hint()}")


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="WiFi Radar: camera-free motion sensing + DSS")
    ap.add_argument("--sim", action="store_true", help="use the simulator instead of the ESP32")
    ap.add_argument("--scenario", default="demo", choices=sorted(SCENARIOS), help="simulator scenario")
    ap.add_argument("--speed", type=float, default=1.0, help="simulator speed (2 = twice as fast)")
    ap.add_argument("--fast", action="store_true", help="simulator + --no-gui: run as fast as possible")
    ap.add_argument("--host", help="ESP32 IP address (overrides config.ESP32_HOST)")
    ap.add_argument("--demo", action="store_true", help="short timers for the live demo")
    ap.add_argument("--armed", action="store_true", help="start ARMED")
    ap.add_argument("--no-gui", action="store_true", help="text only, no window")
    ap.add_argument("--duration", type=float, help="stop after this many seconds")
    ap.add_argument("--record", metavar="LABEL", help="record labelled data: empty / still / walking")
    ap.add_argument("--seed", type=int, default=config.SIM_SEED, help="simulator random seed")
    ap.add_argument("--env", default=config.ACTIVE_ENVIRONMENT, metavar="ROOM",
                    help="use a room trained with train_environment.py (model + tuned settings)")
    ap.add_argument("--no-env", action="store_true", help="ignore ACTIVE_ENVIRONMENT in config.py")
    ap.add_argument("--no-countdown", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.no_env:
        args.env = None
    if args.env and not envs.valid_name(args.env):
        ap.error("--env: only letters, digits, - and _")
    if args.record:
        args.no_gui = True
        if args.duration is None:
            args.duration = 60
    if args.fast and not (args.sim and args.no_gui):
        ap.error("--fast only works with --sim --no-gui")
    if args.fast and args.duration is None and SimSource(args.scenario).duration is None:
        ap.error(f"scenario '{args.scenario}' never ends: add --duration SECONDS")
    return args


def load_environment(args, log=print):
    """The room profile for --env (None without --env). Exits with help if it doesn't exist."""
    if not args.env:
        return None
    profile = envs.load_profile(args.env)
    if profile is None and args.record:          # recording for a new room: create it now
        profile = envs.new_profile(args.env, simulated=args.sim)
        envs.save_profile(profile)
    if profile is None:
        known = ", ".join(envs.list_envs()) or "none yet"
        sys.exit(f"Room '{args.env}' is not trained (trained rooms: {known}).\n"
                 f"Train it with:  python train_environment.py {args.env}\n"
                 "or start without a room:  python wifi_radar.py --no-env")
    if not args.record and not profile.get("classifier"):
        sys.exit(f"Room '{args.env}' has recordings but is not trained yet. Run:\n"
                 f"    python train_environment.py {args.env} --train-only")
    return profile


def build(args, log=print):
    """Create source, DSS, logger, notifier and app (also used by the tests)."""
    t0 = time.time()
    env = load_environment(args, log)
    tuned = {k: v for k, v in (env or {}).get("settings", {}).items() if v is not None}
    board_threshold = config.BOARD_THRESHOLD
    if board_threshold is None and "BOARD_THRESHOLD" in tuned and not args.record:
        board_threshold = tuned["BOARD_THRESHOLD"]
    if args.sim:
        source = SimSource(args.scenario, threshold=config.SIM_THRESHOLD, seed=args.seed, start_time=t0)
        source_text = f"SIMULATOR · scenario '{args.scenario}'" + (f" · x{args.speed:g}" if args.speed != 1 else "")
    else:
        from espectre_client import EspectreSource
        from find_board import resolve_host
        host = args.host
        if not host:
            if config.ESP32_HOST == "auto":
                log("Looking for the ESP32 on this network (about 3 s)...")
            host = resolve_host(config.ESP32_HOST)
        if not host:
            sys.exit("\nNo ESPectre board found on this network.\n"
                     "  - Is this laptop on the phone hotspot? Is the board powered and flashed?\n"
                     "  - Run  python find_board.py  for a checklist, or\n"
                     "  - try the simulator:  python wifi_radar.py --sim")
        source = EspectreSource(host, config.ESP32_PORT, config.ESPECTRE_ORIGIN,
                                config.CONNECT_TIMEOUT_S, config.NO_DATA_RECONNECT_S,
                                config.BOARD_DETECTOR, board_threshold, log=log).start()
        source_text = f"LIVE ESP32 · {host}"
    if env:
        source_text += f" · room '{env['name']}'" + (" (SIMULATED)" if env.get("simulated") else "")

    engine = DecisionEngine.from_config(config, demo=args.demo, start_time=t0)
    if "PRESENCE_MIN_RATIO" in tuned and not args.record:
        engine.presence_min_ratio = tuned["PRESENCE_MIN_RATIO"]
    if args.armed:
        engine.set_armed(True, t0)
    record_folder = envs.recordings_dir(env["name"]) if env else config.RECORDINGS_FOLDER
    logger = SessionLogger(config.LOG_FOLDER, "sim" if args.sim else "live", args.record or "",
                           record_folder)
    if env and not args.record:
        logger.note(t0, f"room '{env['name']}' settings: {tuned or 'defaults'}")
        if tuned:
            log(f"Room '{env['name']}': using tuned settings {tuned}")
    notifier = TelegramNotifier(config.TELEGRAM_ENABLED, config.TELEGRAM_TOKEN,
                                config.TELEGRAM_CHAT_ID, log=log)
    classifier = None
    if config.USE_CLASSIFIER and not args.record:
        if env:
            path = envs.model_path(env["name"])
        else:
            path = config.SIM_CLASSIFIER_FILE if args.sim else config.CLASSIFIER_FILE
        classifier = ActivityClassifier.load(path, log=log)
        if classifier and classifier.simulated and not args.sim:
            log("Classifier not used: it was trained on SIMULATED data. Record real data and run "
                "python train_classifier.py (or train_environment.py ROOM) to use it with the board.")
            classifier = None
    app = RadarApp(source, engine, logger, notifier, classifier, config.GRAPH_SECONDS, log=log,
                   snapshot_on_alert=config.TELEGRAM_SNAPSHOT_ON_ALERT)
    return app, source_text, t0


def make_clock(args, t0):
    if not args.sim or args.speed == 1:
        return time.time
    return lambda: t0 + (time.time() - t0) * args.speed


def run_console(app, args, clock, t0):
    """Text mode: prints every decision change and a status line every second."""
    sim_len = getattr(app.source, "duration", None)
    end = args.duration if args.duration else (sim_len if args.fast else None)
    now, printed, last_status = t0, 0, -1e9
    try:
        while True:
            now = now + 0.25 if args.fast else clock()
            st = app.step(now)
            # print the decisions that changed since the last loop
            total = sum(app.counts.values())
            if total > printed:
                for t, d, risk in list(app.events)[-min(total - printed, len(app.events)):]:
                    print(f"[{time.strftime('%H:%M:%S', time.localtime(t))}] +{t - t0:6.1f}s  "
                          f"{d.level:7} {d.rule:3} {d.title:18} risk {risk:3}  | {d.reasons[0]}" + " " * 10)
                printed = total
            if not args.fast and st and now - last_status >= 1.0:
                f = st.facts
                score = f"{f['score']:.2f}" if f["sensor_ok"] else " -- "
                line = (f"  score {score} thr {f['threshold']:.2f} "
                        f"{'MOTION' if f['motion_now'] else 'idle  '} | {st.decision.title:16} "
                        f"| risk {st.risk:3} {st.risk_label:6} | {'ARMED' if app.armed else 'disarmed'}")
                if args.record:
                    line = f"  recording '{args.record}' {now - t0:4.0f}/{args.duration:.0f} s |" + line
                print(line, end="\r", flush=True)
                last_status = now
            if end is not None and now - t0 >= end:
                break
            if not args.fast:
                time.sleep(config.REFRESH_MS / 1000)
    except KeyboardInterrupt:
        pass
    print()


def main(argv=None):
    fix_console()
    args = parse_args(argv)
    if args.record and not args.sim and not args.no_countdown:
        print(f"Recording '{args.record}' for {args.duration:.0f} s starts in 5 s: get into position "
              f"({'leave the room' if args.record == 'empty' else 'stay in the room'}).")
        time.sleep(5)
    app, source_text, t0 = build(args)
    clock = make_clock(args, t0)
    notifier_problem = app.notifier.problem()
    if config.TELEGRAM_ENABLED and notifier_problem:
        print("Telegram: " + notifier_problem)
    if app.classifier:
        print("Classifier loaded (" + ("trained on SIMULATED data" if app.classifier.simulated
                                       else "trained on your recordings") + ").")
    print(f"Source: {source_text}   |   timers: {'DEMO (short)' if args.demo else 'normal'}   |   "
          f"log: {app.logger.session_path}")

    try:
        if args.no_gui:
            run_console(app, args, clock, t0)
        else:
            from dashboard import Dashboard
            dash = Dashboard(app, clock, source_text, app.notifier, config.SNAPSHOT_FOLDER,
                             config.REFRESH_MS, config.GRAPH_SECONDS, is_sim=args.sim)
            dash.run()
    finally:
        app.source.stop()
        app.logger.close()
        counts = ", ".join(f"{k}: {v}" for k, v in sorted(app.counts.items())) or "none"
        print(f"\nSaved {app.logger.session_path}\n      {app.logger.events_path}")
        print(f"Decision changes per rule: {counts}")
        if args.record and args.env:
            print(f"Then train the room:  python train_environment.py {args.env} --train-only")
        elif args.record:
            print("Record the other labels too, then run:  python train_classifier.py")
        else:
            print("Make charts for the report:  python plot_session.py")


if __name__ == "__main__":
    main()

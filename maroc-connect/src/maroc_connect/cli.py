from __future__ import annotations

import argparse
import json


def main():
    parser = argparse.ArgumentParser(description="Maroc Connect — pipeline et exploitation")
    parser.add_argument("command", choices=["acquire", "prepare", "select", "evaluate", "promote", "rollback", "forecast", "pipeline", "explain", "replay", "monitor"])
    parser.add_argument("--no-tracking", action="store_true", help="Désactive MLflow pour les tests hors ligne")
    args = parser.parse_args()
    from maroc_connect import data, training
    if args.command == "acquire":
        result = data.acquire()
    elif args.command == "prepare":
        result = data.prepare()
    elif args.command == "select":
        result = training.select()
    elif args.command == "evaluate":
        result = training.evaluate(tracking=not args.no_tracking)
    elif args.command == "promote":
        result = training.promote()
    elif args.command == "rollback":
        result = training.rollback()
    elif args.command == "forecast":
        from maroc_connect.serving import forecast, load_bundle
        result = forecast(load_bundle())
    elif args.command == "explain":
        from maroc_connect.explain import explain
        result = explain()
    elif args.command == "replay":
        from maroc_connect.operations import replay
        result = replay()
    elif args.command == "monitor":
        from maroc_connect.operations import monitor
        result = monitor()
    else:
        data.prepare()
        training.select()
        result = training.evaluate(tracking=not args.no_tracking)
        # Le workflow produit un candidat ; la promotion reste une commande explicite.
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

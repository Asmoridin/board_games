#!/usr/bin/env python3
"""Win-loss statistics and faction suggestions from a Root play log.

One game per line, semicolon-separated:
    my_faction;opponent;opponent_faction[;opponent;opponent_faction...];winner

Usage:
    python root_stats.py

Reads "Data/Root WL.txt", relative to the folder this script is in,
and writes the results to RootOut.txt in that same folder.

The winner is recorded as "Me" when you win.
"""
import sys
from collections import Counter
from contextlib import redirect_stdout
from dataclasses import dataclass
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "Data" / "Root WL.txt"
OUTPUT_FILE = Path(__file__).resolve().parent / "RootOut.txt"

PLAYER_THRESHOLDS = [17,18,21,25,28]

# Remove any factions you don't own, so they are never suggested.
FACTIONS = [
    # Base game
    "Marquise de Cat", "Eyrie Dynasties", "Woodland Alliance", "Vagabond",
    # Riverfolk
    "Riverfolk Company", "Lizard Cult",
    # Underworld
    "Underground Duchy", "Corvid Conspiracy",
    # Marauder
    "Lord of the Hundreds", "Keepers in Iron",
    # Homeland
    "Lilypad Diaspora", "Twilight Council", "Knaves of the Deepwood",
]


@dataclass
class Game:
    """
    Data class to fold information about a single game into a single object, for easier processing.
    """
    my_faction: str
    opponents: list  # [(name, faction), ...]
    winner: str
    won: bool


def parse_games(path):
    """Parse the play log, skipping (and reporting) malformed lines."""
    canonical = {f.casefold(): f for f in FACTIONS}
    games = []

    def faction(name, line_no):
        if name.casefold() not in canonical:
            print(f"Warning: line {line_no}: unknown faction {name!r}", file=sys.stderr)
        return canonical.get(name.casefold(), name)

    with open(path, encoding="utf-8-sig") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            fields = [field.strip() for field in line.strip().split(";")]
            # faction + (name, faction) pairs + winner = an even count, at least 4
            if len(fields) < 4 or len(fields) % 2 or not all(fields):
                print(f"Warning: line {line_no}: malformed, skipped", file=sys.stderr)
                continue

            mine, *middle, winner = fields
            opponents = [
                (name, faction(opp_faction, line_no))
                for name, opp_faction in zip(middle[::2], middle[1::2])
            ]
            won = winner.casefold() == "me"
            if not won and winner.casefold() not in {n.casefold() for n, _ in opponents}:
                print(f"Warning: line {line_no}: winner {winner!r} is neither you nor "
                      "an opponent, skipped", file=sys.stderr)
                continue

            games.append(Game(faction(mine, line_no), opponents, winner, won))
    return games


def record(games):
    """
    Calculate the win-loss record for a list of games.
    """
    wins = sum(game.won for game in games)
    pct = 100 * wins / len(games) if games else 0
    return f"{wins}-{len(games) - wins} ({pct:.0f}%)"


def print_table(title, rows):
    print(f"\n{title}")
    width = max(len(label) for label, _ in rows)
    for label, value in rows:
        print(f"  {label:<{width}}  {value}")


def grouped(games, keys_for_game):
    """Group games by each key, most-played first."""
    groups = {}
    for game in games:
        for key in keys_for_game(game):
            groups.setdefault(key, []).append(game)
    return sorted(groups.items(), key=lambda item: (-len(item[1]), str(item[0])))


def print_stats(games):
    print(f"Games played: {len(games)}")
    print(f"Overall record: {record(games)}")

    print_table("By your faction", [
        (name, record(subset))
        for name, subset in grouped(games, lambda g: [g.my_faction])
    ])
    print_table("By player count", [
        (f"{count} players", record(subset))
        for count, subset in sorted(grouped(games, lambda g: [len(g.opponents) + 1]))
    ])
    print_table("Your record in games with each opponent", [
        (name, f"{record(subset)}, they won {sum(g.winner == name for g in subset)}")
        for name, subset in grouped(games, lambda g: {n for n, _ in g.opponents})
    ])
    print_table("Your record against each faction", [
        (name, f"{record(subset)}, it won "
               f"{sum((g.winner, name) in g.opponents for g in subset)}")
        for name, subset in grouped(games, lambda g: {f for _, f in g.opponents})
    ])


def suggest_factions(games, count=3):
    """Rank by fewest plays, then fewest wins, then alphabetically."""
    plays = Counter(game.my_faction for game in games)
    wins = Counter(game.my_faction for game in games if game.won)
    ranked = sorted(FACTIONS, key=lambda f: (plays[f], wins[f], f))

    print("\nSuggested factions:")
    for faction in ranked[:count]:
        print(f"{faction} (played {plays[faction]} time(s), won {wins[faction]})")


def main():
    if not DATA_FILE.is_file():
        sys.exit(f"Data file not found: {DATA_FILE}")

    games = parse_games(DATA_FILE)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as out, redirect_stdout(out):
        if games:
            print_stats(games)
        else:
            print("No valid games found.")
        suggest_factions(games)


if __name__ == "__main__":
    main()

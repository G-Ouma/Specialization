"""Made-up clubs, players and matches, with some players entered twice on purpose.

Names are random combinations of common first names and surnames, so a match with a real person is a
coincidence. The same seed always makes the same data, and the generator knows which players are
duplicates, so the spotting can be marked against the right answers.

Run it with: python -m app.sample_data
"""

import argparse
import random
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from sqlalchemy import delete, select

from app.models import Appearance, Event, Match, Merge, MergeChange, NotDuplicate, Player, Team

TEAMS = ["Acacia FC", "Baobab United", "Coral Coast FC", "Flamingo Town", "Highland City", "Jacaranda Athletic", "Lakeside Rovers", "Savanna Stars"]

FIRST_NAMES = [
    "Abdi", "Allan", "Brian", "Collins", "Daniel", "Dennis", "Edwin", "Eric", "Felix", "Francis", "George", "Hassan", "Ian", "James",
    "John", "Joseph", "Kevin", "Mohamed", "Moses", "Nicholas", "Patrick", "Peter", "Philip", "Samuel", "Stephen", "Victor", "Yusuf",
]
SURNAMES = [
    "Achieng", "Ali", "Barasa", "Cheruiyot", "Hassan", "Juma", "Kamau", "Kariuki", "Kiprop", "Kiptoo", "Maina", "Mutua", "Mwangi",
    "Ng'ang'a", "Njoroge", "Ochieng", "Odhiambo", "Okoth", "Omondi", "Onyango", "Otieno", "Ouma", "Simiyu", "Wafula", "Wanjala", "Were",
]
# Different ways the same first name gets typed
SPELLINGS = {
    "Brian": "Bryan", "Dennis": "Denis", "Eric": "Erick", "Hassan": "Hasan", "Ian": "Iain", "Mohamed": "Muhammad",
    "Nicholas": "Nicolas", "Philip": "Phillip", "Stephen": "Steven", "Yusuf": "Yussuf",
}

# Position, how many of a 16-player squad play there, and how many of them start
SQUAD = [("Goalkeeper", 2, 1), ("Defender", 5, 4), ("Midfielder", 5, 4), ("Forward", 4, 2)]
ATTACK_WEIGHT = {"Goalkeeper": 0, "Defender": 1, "Midfielder": 3, "Forward": 6}

DUPLICATES = 16
NAMESAKES = 4
SEASON_START = date(2026, 2, 7)


@dataclass
class SamplePlayer:
    name: str
    date_of_birth: date | None
    team: str
    position: str
    shirt_number: int | None


@dataclass
class SampleAppearance:
    match: int
    player: int
    team: str
    minutes: int


@dataclass
class SampleEvent:
    match: int
    player: int
    kind: str
    minute: int


@dataclass
class Duplicate:
    """Two entries for one person: the positions of both in the player list, and the mistakes made."""
    original: int
    copy: int
    mistakes: list[str]


@dataclass
class Dataset:
    players: list[SamplePlayer] = field(default_factory=list)
    matches: list[tuple[date, str, str]] = field(default_factory=list)
    appearances: list[SampleAppearance] = field(default_factory=list)
    events: list[SampleEvent] = field(default_factory=list)
    duplicates: list[Duplicate] = field(default_factory=list)
    # Pairs with the same name who really are two people
    namesakes: list[tuple[int, int]] = field(default_factory=list)


def make_dataset(seed=1):
    rng = random.Random(seed)
    data = Dataset()
    add_players(data, rng)
    add_namesakes(data, rng)
    add_matches(data, rng)
    add_duplicates(data, rng)
    return data


def random_birthday(rng):
    return date(1992, 1, 1) + timedelta(days=rng.randrange(15 * 365))


def add_players(data, rng):
    used = set()
    for team in TEAMS:
        shirts = rng.sample(range(2, 40), 15)
        for position, count, _ in SQUAD:
            for number in range(count):
                while True:
                    first = rng.choice(FIRST_NAMES)
                    middle, last = rng.sample([name for name in SURNAMES if name != first], 2)
                    if (first, last) not in used:
                        break
                used.add((first, last))
                name = f"{first} {middle} {last}" if rng.random() < 0.4 else f"{first} {last}"
                shirt = 1 if position == "Goalkeeper" and number == 0 else shirts.pop()
                data.players.append(SamplePlayer(name, random_birthday(rng), team, position, shirt))


def add_namesakes(data, rng):
    """Give some players the same name as somebody at another club."""
    chosen = rng.sample(range(len(data.players)), NAMESAKES * 4)
    while len(data.namesakes) < NAMESAKES:
        first, second = chosen.pop(), chosen.pop()
        if data.players[first].team != data.players[second].team:
            data.players[second].name = data.players[first].name
            data.namesakes.append((first, second))


def add_matches(data, rng):
    """Every club plays every other club at home and away, one round a week."""
    for week, pairs in enumerate(fixtures(TEAMS)):
        for home, away in pairs:
            match = len(data.matches)
            data.matches.append((SEASON_START + timedelta(weeks=week), home, away))
            for team in (home, away):
                play(data, rng, match, team)


def fixtures(teams):
    """The usual round-robin: one team stays put while the others rotate around it."""
    fixed, rest = teams[0], list(teams[1:])
    rounds = []
    for week in range(len(rest)):
        order = [fixed] + rest
        pairs = [(order[i], order[-1 - i]) for i in range(len(order) // 2)]
        rounds.append([(b, a) if week % 2 else (a, b) for a, b in pairs])
        rest = rest[1:] + rest[:1]
    return rounds + [[(away, home) for home, away in pairs] for pairs in rounds]


def play(data, rng, match, team):
    """One team's side of a match: who played, for how long, and what they did."""
    starters, bench = [], []
    for position, _, starting in SQUAD:
        squad = [i for i, player in enumerate(data.players) if player.team == team and player.position == position]
        rng.shuffle(squad)
        starters += squad[:starting]
        bench += squad[starting:]

    # When each player came on and went off
    on_pitch = {player: (0, 90) for player in starters}
    outfield_bench = [i for i in bench if data.players[i].position != "Goalkeeper"]
    going_off = [i for i in starters if data.players[i].position != "Goalkeeper"]
    for coming_on, off in zip(rng.sample(outfield_bench, 3), rng.sample(going_off, 3)):
        minute = rng.randint(46, 85)
        on_pitch[off] = (0, minute)
        on_pitch[coming_on] = (minute, 90)

    for player, (start, end) in on_pitch.items():
        data.appearances.append(SampleAppearance(match, player, team, end - start))

    def pick(minute, exclude=None):
        # Strictly inside the player's time, so nobody acts in the minute they are swapped
        available = [i for i, (start, end) in on_pitch.items() if start < minute < end and i != exclude]
        return rng.choices(available, [ATTACK_WEIGHT[data.players[i].position] for i in available])[0]

    for _ in range(rng.randint(5, 14)):
        minute = rng.randint(1, 89)
        shooter = pick(minute)
        scored = rng.random() < 0.13
        data.events.append(SampleEvent(match, shooter, "goal" if scored else "shot", minute))
        if scored and rng.random() < 0.7:
            data.events.append(SampleEvent(match, pick(minute, exclude=shooter), "assist", minute))

    for player in rng.sample(list(on_pitch), rng.randint(0, 3)):
        start, end = on_pitch[player]
        data.events.append(SampleEvent(match, player, "yellow_card", rng.randint(start + 1, end - 1)))


def add_duplicates(data, rng):
    """Enter some players a second time, and split their matches between the two entries."""
    namesakes = {player for pair in data.namesakes for player in pair}
    candidates = [i for i in range(len(data.players)) if i not in namesakes and len(matches_of(data, i)) >= 6]
    for number, original in enumerate(rng.sample(candidates, DUPLICATES)):
        copy = len(data.players)
        entry, mistakes = enter_again(data.players[original], rng)
        data.players.append(entry)
        data.duplicates.append(Duplicate(original, copy, mistakes))

        # The second entry gets the player's later matches
        played = matches_of(data, original)
        switch = rng.randint(2, len(played) - 2)
        later = set(played[switch:])
        for row in data.appearances + data.events:
            if row.player == original and row.match in later:
                row.player = copy

        # For every fourth duplicate, the second entry was made in the middle of a match
        if number % 4 == 0:
            split_match(data, original, copy, played[switch])


def matches_of(data, player):
    return sorted(row.match for row in data.appearances if row.player == player)


def split_match(data, original, copy, match):
    """Share one match between both entries, as if the second was added during the game."""
    whole = next(row for row in data.appearances if row.player == copy and row.match == match)
    first_half = whole.minutes // 2
    whole.minutes -= first_half
    data.appearances.append(SampleAppearance(match, original, whole.team, first_half))
    events = sorted((row for row in data.events if row.player == copy and row.match == match), key=lambda row: row.minute)
    for row in events[:len(events) // 2]:
        row.player = original


def enter_again(player, rng):
    """The same person typed in again with the kind of mistakes people make."""
    names = player.name.split()
    choices = {"swapped names": " ".join([names[-1], *names[:-1]]), "typing mistake": mistype(player.name, rng), "initial only": f"{names[0][0]}. {names[-1]}"}
    if len(names) == 3:
        choices["middle name left out"] = f"{names[0]} {names[-1]}"
    if names[0] in SPELLINGS:
        choices["different spelling"] = " ".join([SPELLINGS[names[0]], *names[1:]])
    if "'" in player.name:
        choices["apostrophe left out"] = player.name.replace("'", "")
    mistake = rng.choice(list(choices))
    entry, mistakes = replace(player, name=choices[mistake]), [mistake]

    born = player.date_of_birth
    chance = rng.random()
    if chance < 0.25:
        entry.date_of_birth = None
        mistakes.append("no date of birth")
    elif chance < 0.45 and born.day <= 12 and born.day != born.month:
        entry.date_of_birth = date(born.year, born.day, born.month)
        mistakes.append("day and month swapped")
    if rng.random() < 0.3:
        entry.shirt_number = None
        mistakes.append("no shirt number")
    return entry, mistakes


def mistype(name, rng):
    """Swap two letters that sit next to each other inside a word."""
    places = [i for i in range(1, len(name) - 1) if name[i:i + 2].isalpha() and name[i:i + 2].islower() and name[i] != name[i + 1]]
    place = rng.choice(places)
    return name[:place] + name[place + 1] + name[place] + name[place + 2:]


def save(session, data):
    """Add the data to an empty database. Returns the database ID of each player, in list order."""
    teams = {name: Team(name=name) for name in TEAMS}
    session.add_all(teams.values())
    session.flush()

    players = [
        Player(name=p.name, date_of_birth=p.date_of_birth, team_id=teams[p.team].id, position=p.position, shirt_number=p.shirt_number)
        for p in data.players
    ]
    matches = [Match(played_on=day, home_team_id=teams[home].id, away_team_id=teams[away].id) for day, home, away in data.matches]
    session.add_all(players + matches)
    session.flush()

    session.add_all(
        Appearance(match_id=matches[a.match].id, player_id=players[a.player].id, team_id=teams[a.team].id, minutes=a.minutes)
        for a in data.appearances
    )
    session.flush()
    session.add_all(Event(match_id=matches[e.match].id, player_id=players[e.player].id, kind=e.kind, minute=e.minute) for e in data.events)
    session.flush()
    return [player.id for player in players]


def clear(session):
    for table in (MergeChange, Merge, NotDuplicate, Event, Appearance, Match, Player, Team):
        session.execute(delete(table))


def main():
    from app.database import SessionLocal, upgrade_database

    parser = argparse.ArgumentParser(description="Fill the database with made-up players and matches.")
    parser.add_argument("--replace", action="store_true", help="delete everything in the database first")
    options = parser.parse_args()

    upgrade_database()
    data = make_dataset()
    with SessionLocal.begin() as session:
        if options.replace:
            clear(session)
        elif session.scalar(select(Team.id).limit(1)):
            raise SystemExit("The database already has data. Use --replace to delete it and start again.")
        save(session, data)
    print(f"Added {len(TEAMS)} clubs, {len(data.matches)} matches and {len(data.players)} players. {len(data.duplicates)} players are in there twice.")


if __name__ == "__main__":
    main()

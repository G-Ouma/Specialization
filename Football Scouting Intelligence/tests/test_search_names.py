from app.database import TestSessionLocal
from app.models import Competition, Player, PlayerStatistics, Season, Team
from app.queries import search_players
from app.text import search_key


def test_search_key_drops_accents_and_case():
    assert search_key("Mesut Özil") == "mesut ozil"
    assert search_key("Ángel Di María") == "angel di maria"
    assert search_key("Martin Ødegaard") == "martin odegaard"
    assert search_key("Pierre-Emerick Aubameyang") == "pierre emerick aubameyang"
    assert search_key(None) is None


def test_search_name_follows_the_name():
    player = Player(name="Zlatan Ibrahimović")
    assert player.search_name == "zlatan ibrahimovic"

    player.name = "Luka Modrić"
    assert player.search_name == "luka modric"


def test_search_finds_players_without_typing_accents():
    with TestSessionLocal() as session:
        player = Player(name="Mesut Özil", position="Attacking Midfielder")
        session.add(player)
        session.flush()
        session.add(PlayerStatistics(
            player_id=player.id,
            team_id=session.query(Team).first().id,
            competition_id=session.query(Competition).first().id,
            season_id=session.query(Season).first().id,
            position="Attacking Midfielder",
        ))
        session.commit()

    for query in ("ozil", "Özil", "MESUT OZIL", "esut oz"):
        names = [row[0].name for row in search_players(name=query, session_factory=TestSessionLocal)]
        assert names == ["Mesut Özil"], query

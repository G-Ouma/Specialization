from pydantic import BaseModel



class PlayerResponse(BaseModel):
    model_config = {
        "from_attributes": True
    }

    name: str
    position: str | None = None
    team: str | None = None
    competition: str | None = None
    country: str | None = None
    season: str | None = None
    estimated_minutes: float | None = None

    goals: int | None = None
    assists: int | None = None

    pass_accuracy: float | None = None
    interceptions: int | None = None
    tackles_won: int | None = None
    key_passes: int | None = None
    chances_created: int | None = None
    goals_per_90: float | None = None
    
    # Attacking
    shots: int | None = None
    dribbles: int | None = None
    box_touches: int | None = None

    # Defensive
    tackle_success_rate: float | None = None
    clearances: int | None = None
    blocks: int | None = None
    interceptions_per_90: float | None = None

    # Aerial
    aerial_duels_won: int | None = None
    aerial_duels_success_rate: float | None = None

    # Passing and creativity
    passes_complete_per_90: float | None = None
    progressive_passes_complete: int | None = None
    crosses_attempted: int | None = None
    cross_accuracy: float | None = None




class PlayerProfileResponse(BaseModel):
    model_config = {
        "from_attributes": True
    }

    name: str
    position: str | None = None

    team: str
    competition: str
    season: str

    positional_ranking: dict

    statistics: dict

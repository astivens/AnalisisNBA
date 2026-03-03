# Aplicación Backend FastAPI para NBA Analytics
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
import pandas as pd
import requests
from datetime import datetime, timedelta
import json
from typing import List, Dict, Optional

# Configuración de la API
NBA_API_BASE_URL = "https://stats.nba.com/stats/leaguedashteamstats"
NBA_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Encoding": "gzip, deflate, br",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nba.com/",
    "Origin": "https://www.nba.com",
    "Connection": "keep-alive",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-site",
}


class TeamStats(BaseModel):
    team_name: str
    games_played: int
    wins: int
    losses: int
    win_pct: float
    pace: float
    off_rating: float
    def_rating: float
    net_rating: float


class ComparisonRequest(BaseModel):
    team_a: str
    team_b: str
    season: str


class PredictionResponse(BaseModel):
    winner: str
    confidence: float
    factors: Dict[str, float]


class NBAStatsAPI:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(NBA_HEADERS)

    def get_team_stats(
        self, season: str = "2023-24", season_type: str = "Regular Season"
    ):
        """Obtener estadísticas de equipos de la NBA"""
        params = {"LeagueID": "00", "Season": season, "SeasonType": season_type}

        try:
            response = self.session.get(NBA_API_BASE_URL, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()

            # Procesar datos
            result_sets = data.get("resultSets", [])
            if not result_sets:
                raise HTTPException(status_code=404, detail="No se encontraron datos")

            headers = result_sets[0]["headers"]
            rows = result_sets[0]["rowSet"]

            stats = []
            for row in rows:
                team_data = dict(zip(headers, row))
                stats.append(
                    {
                        "team_name": team_data.get("TEAM_NAME"),
                        "games_played": team_data.get("GP"),
                        "wins": team_data.get("W"),
                        "losses": team_data.get("L"),
                        "win_pct": team_data.get("W_PCT"),
                        "pace": team_data.get("PACE"),
                        "off_rating": team_data.get("OFF_RATING"),
                        "def_rating": team_data.get("DEF_RATING"),
                        "net_rating": team_data.get("NET_RATING"),
                    }
                )

            return stats

        except requests.RequestException as e:
            raise HTTPException(status_code=500, detail=f"Error en la API: {str(e)}")

    def get_todays_games(self):
        """Obtener partidos del día"""
        scoreboard_url = "https://stats.nba.com/stats/scoreboardv3"
        today = datetime.now().strftime("%Y%m%d")

        params = {"GameDate": today, "LeagueID": "00"}

        try:
            response = self.session.get(scoreboard_url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()

            games = []
            for game in data.get("games", []):
                games.append(
                    {
                        "home_team": game.get("hTeam", {}).get("triCode"),
                        "away_team": game.get("vTeam", {}).get("triCode"),
                        "home_score": game.get("hTeam", {}).get("score", 0),
                        "away_score": game.get("vTeam", {}).get("score", 0),
                        "status": game.get("gameStatusText", "PENDIENTE"),
                    }
                )

            return games

        except requests.RequestException as e:
            raise HTTPException(status_code=500, detail=f"Error en la API: {str(e)}")

    def get_team_comparison(self, team_a: str, team_b: str, season: str = "2023-24"):
        """Comparar dos equipos"""
        team_stats = self.get_team_stats(season)

        team_a_data = next((t for t in team_stats if t["team_name"] == team_a), None)
        team_b_data = next((t for t in team_stats if t["team_name"] == team_b), None)

        if not team_a_data or not team_b_data:
            raise HTTPException(status_code=404, detail="Equipos no encontrados")

        comparison = {
            "team_a": team_a_data,
            "team_b": team_b_data,
            "comparison": {
                "win_pct_diff": team_a_data["win_pct"] - team_b_data["win_pct"],
                "pace_diff": team_a_data["pace"] - team_b_data["pace"],
                "off_rating_diff": team_a_data["off_rating"]
                - team_b_data["off_rating"],
                "def_rating_diff": team_a_data["def_rating"]
                - team_b_data["def_rating"],
                "net_rating_diff": team_a_data["net_rating"]
                - team_b_data["net_rating"],
            },
        }

        return comparison

    def predict_game_outcome(self, team_a: str, team_b: str, season: str = "2023-24"):
        """Predecir resultado de un juego"""
        comparison = self.get_team_comparison(team_a, team_b, season)

        # Modelo simple basado en net rating
        net_rating_diff = comparison["comparison"]["net_rating_diff"]

        # Calcular probabilidad (modelo básico)
        if net_rating_diff > 0:
            winner = team_a
            confidence = min(0.75 + net_rating_diff * 0.05, 0.95)
        else:
            winner = team_b
            confidence = min(0.75 - net_rating_diff * 0.05, 0.95)

        factors = {
            "net_rating_advantage": net_rating_diff,
            "home_court_advantage": 0.05,  # Asumir 5% ventaja local
            "pace_advantage": comparison["comparison"]["pace_diff"],
            "offensive_advantage": comparison["comparison"]["off_rating_diff"],
            "defensive_advantage": comparison["comparison"]["def_rating_diff"],
        }

        return {"winner": winner, "confidence": confidence, "factors": factors}


app = FastAPI(title="NBA Analytics API", version="1.0.0")

# Middleware para CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inicializar API
nba_api = NBAStatsAPI()


@app.on_event("startup")
async def startup_event():
    """Evento de inicio de la aplicación"""
    print("NBA Analytics API iniciada")


@app.get("/")
async def root():
    return {"message": "NBA Analytics API", "version": "1.0.0"}


@app.get("/api/stats")
async def get_stats(season: str = "2023-24", season_type: str = "Regular Season"):
    """Obtener estadísticas de equipos"""
    stats = nba_api.get_team_stats(season, season_type)
    return {"season": season, "data": stats}


@app.get("/api/todays_games")
async def get_todays_games():
    """Obtener partidos del día"""
    games = nba_api.get_todays_games()
    return {"date": datetime.now().strftime("%Y-%m-%d"), "games": games}


@app.post("/api/compare")
async def compare_teams(request: ComparisonRequest):
    """Comparar dos equipos"""
    comparison = nba_api.get_team_comparison(
        request.team_a, request.team_b, request.season
    )
    return comparison


@app.post("/api/predict")
async def predict_outcome(request: ComparisonRequest):
    """Predecir resultado de un juego"""
    prediction = nba_api.predict_game_outcome(
        request.team_a, request.team_b, request.season
    )
    return prediction


@app.get("/api/teams")
async def get_teams():
    """Obtener lista de equipos"""
    # Obtener equipos de la NBA (simplificado)
    teams = [
        "Boston Celtics",
        "Brooklyn Nets",
        "New York Knicks",
        "Philadelphia 76ers",
        "Toronto Raptors",
        "Chicago Bulls",
        "Cleveland Cavaliers",
        "Detroit Pistons",
        "Indiana Pacers",
        "Milwaukee Bucks",
        "Atlanta Hawks",
        "Charlotte Hornets",
        "Miami Heat",
        "Orlando Magic",
        "Washington Wizards",
        "Denver Nuggets",
        "Minnesota Timberwolves",
        "Oklahoma City Thunder",
        "Portland Trail Blazers",
        "Utah Jazz",
        "Golden State Warriors",
        "Los Angeles Clippers",
        "Los Angeles Lakers",
        "Phoenix Suns",
        "Sacramento Kings",
        "Dallas Mavericks",
        "Houston Rockets",
        "Memphis Grizzlies",
        "New Orleans Pelicans",
        "San Antonio Spurs",
    ]
    return {"teams": teams}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)

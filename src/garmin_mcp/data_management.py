"""
Data management functions for Garmin Connect MCP Server
"""
import json
import math
import datetime
from typing import Any, Dict, List, Optional, Union

# The garmin_client will be set by the main file
garmin_client = None


def configure(client):
    """Configure the module with the Garmin client instance"""
    global garmin_client
    garmin_client = client


def _fit_timestamp(date: str) -> str:
    """Timestamp for garminconnect's FIT upload, in this server's local time.

    garminconnect turns the datetime into the FIT timestamp with
    time.mktime(), which reads it as the server's local time and ignores any
    UTC offset. Two cases recorded the weigh-in on the wrong day:
    - a bare date became local midnight; on a UTC server that is 21:00 of the
      day before in Argentina (UTC-3);
    - an offset such as -03:00 was dropped, shifting the time by hours.
    A bare date now goes to 12:00 UTC (the same calendar day from UTC-11 to
    UTC+11) and an offset is converted to the server's local time first.
    """
    value = date.strip()
    if len(value) == 10:
        day = datetime.date.fromisoformat(value)
        moment = datetime.datetime(day.year, day.month, day.day, 12, tzinfo=datetime.timezone.utc)
    else:
        moment = datetime.datetime.fromisoformat(value)
        if moment.tzinfo is None:
            return moment.isoformat(timespec="seconds")
    return moment.astimezone().replace(tzinfo=None).isoformat(timespec="seconds")


def register_tools(app):
    """Register all data management tools with the MCP server app"""
    
    @app.tool()
    async def add_body_composition(
        date: str,
        weight: float,
        percent_fat: Optional[float] = None,
        percent_hydration: Optional[float] = None,
        visceral_fat_mass: Optional[float] = None,
        bone_mass: Optional[float] = None,
        muscle_mass: Optional[float] = None,
        basal_met: Optional[float] = None,
        active_met: Optional[float] = None,
        physique_rating: Optional[int] = None,
        metabolic_age: Optional[float] = None,
        visceral_fat_rating: Optional[int] = None,
        bmi: Optional[float] = None
    ) -> str:
        """Add body composition data
        
        Args:
            date: Date in YYYY-MM-DD format, or the moment of the weigh-in with
                its UTC offset (YYYY-MM-DDThh:mm:ss-03:00) to keep the exact time
            weight: Weight in kg
            percent_fat: Body fat percentage
            percent_hydration: Hydration percentage
            visceral_fat_mass: Visceral fat mass in kg (not grams)
            bone_mass: Bone mass in kg (not grams)
            muscle_mass: Muscle mass in kg (not grams)
            basal_met: Basal metabolic rate in kcal/day
            active_met: Active metabolic rate in kcal/day
            physique_rating: Physique rating
            metabolic_age: Metabolic age
            visceral_fat_rating: Visceral fat rating
            bmi: Body Mass Index
        """
        try:
            # garminconnect 0.3.2 writes these as FIT uint16 values scaled by
            # 100. 0xFFFF is the invalid-value sentinel, not a numeric mass.
            for field, value in {
                "weight": weight, "visceral_fat_mass": visceral_fat_mass,
                "bone_mass": bone_mass, "muscle_mass": muscle_mass,
            }.items():
                if value is not None and (
                    not math.isfinite(value) or not 0 <= value < 655.35
                ):
                    raise ValueError(
                        f"{field} must be a finite value in kg (not grams), "
                        "at least 0 and below 655.35 for FIT encoding"
                    )
            result = garmin_client.add_body_composition(
                _fit_timestamp(date),
                weight=weight,
                percent_fat=percent_fat,
                percent_hydration=percent_hydration,
                visceral_fat_mass=visceral_fat_mass,
                bone_mass=bone_mass,
                muscle_mass=muscle_mass,
                basal_met=basal_met,
                active_met=active_met,
                physique_rating=physique_rating,
                metabolic_age=metabolic_age,
                visceral_fat_rating=visceral_fat_rating,
                bmi=bmi
            )
            return json.dumps(result, indent=2)
        except Exception as e:
            return f"Error adding body composition data: {str(e)}"
    
    @app.tool()
    async def set_blood_pressure(
        systolic: int,
        diastolic: int,
        pulse: int,
        notes: Optional[str] = None
    ) -> str:
        """Set blood pressure values
        
        Args:
            systolic: Systolic pressure (top number)
            diastolic: Diastolic pressure (bottom number)
            pulse: Pulse rate
            notes: Optional notes
        """
        try:
            result = garmin_client.set_blood_pressure(
                systolic, diastolic, pulse, notes=notes
            )
            return json.dumps(result, indent=2)
        except Exception as e:
            return f"Error setting blood pressure values: {str(e)}"
    
    @app.tool()
    async def add_hydration_data(
        value_in_ml: int,
        cdate: str,
        timestamp: str
    ) -> str:
        """Add hydration data
        
        Args:
            value_in_ml: Amount of liquid in milliliters
            cdate: Date in YYYY-MM-DD format
            timestamp: Timestamp in YYYY-MM-DDThh:mm:ss.sss format
        """
        try:
            result = garmin_client.add_hydration_data(
                value_in_ml=value_in_ml,
                cdate=cdate,
                timestamp=timestamp
            )
            return json.dumps(result, indent=2)
        except Exception as e:
            return f"Error adding hydration data: {str(e)}"

    return app

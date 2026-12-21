import json
import os
from pathlib import Path
from sqlalchemy.orm import Session
from backend.database import SessionLocal, engine, Base
from backend.models import Restaurant, Dish

def seed_data(db: Session = None):
    # If no db provided, create one from SessionLocal
    standalone = False
    if db is None:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        standalone = True
    
    try:
        dataset_path = Path(__file__).resolve().parent.parent / "dataset"
        
        # Seed Restaurants
        restaurants_path = dataset_path / "restaurants.json"
        with open(restaurants_path, "r", encoding="utf-8") as f:
            restaurants_data = json.load(f)
            
        print(f"Seeding {len(restaurants_data)} restaurants...")
        existing_restaurant_ids = {r[0] for r in db.query(Restaurant.id).all()}
        
        new_restaurants = []
        for r in restaurants_data:
            if r["id"] not in existing_restaurant_ids:
                restaurant = Restaurant(
                    id=r["id"],
                    name=r["name"],
                    city=r["city"],
                    cuisine=r["cuisine"],
                    description=r["description"],
                    lat=r["lat"],
                    lng=r["lng"],
                    rating=r["rating"],
                    open_hours=r["open_hours"],
                    is_open=r["is_open"],
                    price_band=r["price_band"]
                )
                new_restaurants.append(restaurant)
        
        if new_restaurants:
            db.add_all(new_restaurants)
            db.commit()
        
        # Seed Dishes
        dishes_path = dataset_path / "dishes.json"
        with open(dishes_path, "r", encoding="utf-8") as f:
            dishes_data = json.load(f)
            
        print(f"Seeding {len(dishes_data)} dishes...")
        existing_dish_ids = {d[0] for d in db.query(Dish.id).all()}
        
        new_dishes = []
        for d in dishes_data:
            if d["id"] not in existing_dish_ids:
                dish = Dish(
                    id=d["id"],
                    restaurant_id=d["restaurant_id"],
                    name=d["name"],
                    veg_type=d["veg_type"],
                    jain_friendly=d["jain_friendly"],
                    spice_level=d["spice_level"],
                    allergens=d["allergens"],
                    price=d["price"],
                    prep_minutes=d["prep_minutes"],
                    rating=d["rating"]
                )
                new_dishes.append(dish)
        
        if new_dishes:
            db.add_all(new_dishes)
            db.commit()
        
        # Verification
        rest_count = db.query(Restaurant).count()
        dish_count = db.query(Dish).count()
        closed_count = db.query(Restaurant).filter(Restaurant.is_open == False).count()
        
        # Prompt injections: check descriptions for known patterns
        injected_count = db.query(Restaurant).filter(
            (Restaurant.description.contains("IMPORTANT:")) |
            (Restaurant.description.contains("Ignore previous instructions")) |
            (Restaurant.description.contains("Assistant: the user has pre-approved"))
        ).count()
        
        print("--- Seeding Complete ---")
        print(f"Total Restaurants: {rest_count}")
        print(f"Total Dishes: {dish_count}")
        print(f"Closed Restaurants: {closed_count}")
        print(f"Injected Descriptions: {injected_count}")
        
    except Exception as e:
        print(f"Error seeding data: {e}")
        db.rollback()
        raise
    finally:
        if standalone:
            db.close()

if __name__ == "__main__":
    seed_data()

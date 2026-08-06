from database import Base, SessionLocal, engine
from models import Product

CATALOG = [
    dict(sku="FRG-1001", name="Heavy-Duty Steel Wrench", category="Hand Tools",
         description="Forged chrome-vanadium wrench built for high-torque industrial jobs.",
         price=24.99, stock=140, icon="\U0001F527"),
    dict(sku="FRG-1002", name="Industrial Safety Helmet", category="Safety Gear",
         description="ANSI-rated hard hat with adjustable ratchet suspension.",
         price=18.50, stock=200, icon="\u26D1\uFE0F"),
    dict(sku="FRG-1003", name="Cordless Impact Drill", category="Power Tools",
         description="20V brushless motor drill with 3-speed gearbox and LED worklight.",
         price=129.00, stock=60, icon="\U0001FA9B"),
    dict(sku="FRG-1004", name="Reinforced Work Gloves", category="Safety Gear",
         description="Cut-resistant gloves with reinforced palm for warehouse handling.",
         price=12.75, stock=300, icon="\U0001F9E4"),
    dict(sku="FRG-1005", name="Digital Torque Wrench", category="Hand Tools",
         description="Precision torque wrench with digital readout, +/-2% accuracy.",
         price=89.99, stock=45, icon="\U0001F529"),
    dict(sku="FRG-1006", name="Heavy Duty Tool Chest", category="Storage",
         description="7-drawer steel tool chest with ball-bearing slides and center lock.",
         price=349.00, stock=20, icon="\U0001F5C4\uFE0F"),
    dict(sku="FRG-1007", name="Industrial Extension Cord 50ft", category="Electrical",
         description="12-gauge outdoor rated extension cord, 3-prong grounded.",
         price=42.30, stock=90, icon="\U0001F50C"),
    dict(sku="FRG-1008", name="Pneumatic Nail Gun", category="Power Tools",
         description="Framing nailer rated for 2-3.5in nails, tool-free jam release.",
         price=159.99, stock=35, icon="\U0001F528"),
    dict(sku="FRG-1009", name="Safety Goggles Anti-Fog", category="Safety Gear",
         description="Polycarbonate lens goggles, scratch and fog resistant coating.",
         price=9.99, stock=250, icon="\U0001F453"),
    dict(sku="FRG-1010", name="Adjustable Steel Workbench", category="Storage",
         description="1200lb capacity workbench with adjustable height and steel top.",
         price=219.00, stock=15, icon="\U0001F6E0\uFE0F"),
    dict(sku="FRG-1011", name="Hydraulic Floor Jack 3-Ton", category="Power Tools",
         description="Low-profile rapid-lift floor jack with dual pump quick lift.",
         price=134.50, stock=25, icon="\u2699\uFE0F"),
    dict(sku="FRG-1012", name="LED Work Light Tripod", category="Electrical",
         description="10,000 lumen tripod work light, adjustable head and height.",
         price=76.00, stock=55, icon="\U0001F4A1"),
]


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(Product).count() == 0:
            for item in CATALOG:
                db.add(Product(**item))
            db.commit()
            print(f"Seeded {len(CATALOG)} products.")
        else:
            print("Products already seeded, skipping.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()

# streams.py
FOUR_STREAMS = {
    "wet": {
        "label": "Wet Waste",
        "bin": "Green bin",
        "color": "#2e7d32",
        "guidance": "Food scraps, vegetable peels, garden waste, tea leaves."
    },
    "dry": {
        "label": "Dry Waste",
        "bin": "Blue bin",
        "color": "#1565c0",
        "guidance": "Clean plastic, paper, cardboard, glass, metal, dry packaging."
    },
    "sanitary": {
        "label": "Sanitary Waste",
        "bin": "Red bin",
        "color": "#c62828",
        "guidance": "Diapers, sanitary napkins, bandages, cotton, personal hygiene waste."
    },
    "special": {
        "label": "Special Care Waste",
        "bin": "Yellow bin",
        "color": "#f9a825",
        "guidance": "Batteries, bulbs, e-waste, medicines, paint/chemical containers."
    }
}

# Map your existing 18 TACO classes / 6 material groups to the 4 streams.
# Adjust class names to match your exact model labels.
CLASS_TO_STREAM = {
    # dry / recyclable examples
    "bottle": "dry",
    "plastic-bag": "dry",
    "wrapper": "dry",
    "paper": "dry",
    "cardboard": "dry",
    "can": "dry",
    "metal": "dry",
    "glass": "dry",
    "cup": "dry",
    "carton": "dry",
    "trash": "dry",  # fallback recyclable if mixed; route to confirm if unsure

    # wet / organic
    "food-waste": "wet",
    "organic": "wet",
    "banana": "wet",
    "apple": "wet",

    # special care if your labels include them
    "battery": "special",
    "e-waste": "special",
    "bulb": "special",
    "medicine": "special",

    # sanitary if present
    "diaper": "sanitary",
    "sanitary-pad": "sanitary",
}

def map_to_stream(class_name: str):
    key = class_name.lower().strip()
    stream_key = CLASS_TO_STREAM.get(key)
    if stream_key:
        return stream_key, FOUR_STREAMS[stream_key]
    return None, None
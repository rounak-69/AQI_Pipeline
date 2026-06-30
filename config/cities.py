"""
List of Indian cities tracked by the pipeline.
'waqi_id' is the city slug used in the WAQI feed URL: https://api.waqi.info/feed/{waqi_id}/
Verified against WAQI's city search - if a city stops returning data, search it manually at
https://aqicn.org/here/ and update the slug here.
"""

CITIES = [
    {"city": "Delhi", "state": "Delhi", "waqi_id": "delhi"},
    {"city": "Mumbai", "state": "Maharashtra", "waqi_id": "mumbai"},
    {"city": "Bangalore", "state": "Karnataka", "waqi_id": "bangalore"},
    {"city": "Pune", "state": "Maharashtra", "waqi_id": "pune"},
    {"city": "Kolkata", "state": "West Bengal", "waqi_id": "kolkata"},
    {"city": "Chennai", "state": "Tamil Nadu", "waqi_id": "chennai"},
    {"city": "Hyderabad", "state": "Telangana", "waqi_id": "hyderabad"},
    {"city": "Ahmedabad", "state": "Gujarat", "waqi_id": "ahmedabad"},
    {"city": "Jaipur", "state": "Rajasthan", "waqi_id": "jaipur"},
    {"city": "Lucknow", "state": "Uttar Pradesh", "waqi_id": "lucknow"},
    {"city": "Kanpur", "state": "Uttar Pradesh", "waqi_id": "kanpur"},
    {"city": "Nagpur", "state": "Maharashtra", "waqi_id": "nagpur"},
    {"city": "Patna", "state": "Bihar", "waqi_id": "patna"},
    {"city": "Indore", "state": "Madhya Pradesh", "waqi_id": "indore"},
    {"city": "Bhopal", "state": "Madhya Pradesh", "waqi_id": "bhopal"},
    {"city": "Chandigarh", "state": "Chandigarh", "waqi_id": "chandigarh"},
    {"city": "Guwahati", "state": "Assam", "waqi_id": "guwahati"},
    {"city": "Visakhapatnam", "state": "Andhra Pradesh", "waqi_id": "visakhapatnam"},
]

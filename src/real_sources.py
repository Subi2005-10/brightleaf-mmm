"""
Real public data recorded for Stage 1.

Dates from the Python `holidays` package are read at run time (Diwali, Holi, Eid-ul-Fitr,
Dussehra, Christmas). Everything below was recorded by hand from public sources;
see docs/data_sourcing.md for links and licences.
"""

# Festival dates not in the `holidays` package (public festival calendars)
MANUAL_FESTIVALS = {
    "pongal": ["2022-01-14", "2023-01-15", "2024-01-15"],
    "onam": ["2022-09-08", "2023-08-29", "2024-09-15"],
    "raksha_bandhan": ["2022-08-11", "2023-08-30", "2024-08-19"],
    "ganesh": ["2022-08-31", "2023-09-19", "2024-09-07"],
    "navratri_start": ["2022-09-26", "2023-10-15", "2024-10-03"],
    "new_year": ["2022-12-31", "2023-12-31", "2024-12-31"],
}
FESTIVAL_NAMES = {"pongal": "Pongal", "onam": "Onam (Thiruvonam)", "raksha_bandhan": "Raksha Bandhan",
                  "ganesh": "Ganesh Chaturthi", "navratri_start": "Navratri (start)", "new_year": "New Year's Eve"}

# Festivals taken from the `holidays` package: substring of the holiday name -> event key
HOLIDAYS_PACKAGE_FESTIVALS = {"Diwali": "diwali", "Holi": "holi", "Id-ul-Fitr": "eid",
                              "Dussehra": "dussehra", "Christmas": "christmas"}

# IPL seasons (start, final) - Wikipedia season pages
IPL_SEASONS = [("2022-03-26", "2022-05-29"), ("2023-03-31", "2023-05-28"), ("2024-03-22", "2024-05-26")]

# Marketplace sale events (start date, duration in days) - public announcements, approximate (±3 days)
ECOM_SALES = [("2022-01-17", 7), ("2022-07-23", 7), ("2022-09-23", 21),
              ("2023-01-15", 7), ("2023-07-15", 7), ("2023-10-08", 21),
              ("2024-01-13", 7), ("2024-07-20", 7), ("2024-09-27", 21)]

# All-India CPI (Combined), year-on-year %.
# Jan-2022..Oct-2023: OECD series INDCPALTT02GYM (FRED). Nov-2023..Dec-2024: MOSPI monthly press releases.
CPI_YOY = {
    "2022-01": 6.01, "2022-02": 6.07, "2022-03": 6.95, "2022-04": 7.79, "2022-05": 7.04, "2022-06": 7.01,
    "2022-07": 6.71, "2022-08": 7.00, "2022-09": 7.41, "2022-10": 6.77, "2022-11": 5.88, "2022-12": 5.72,
    "2023-01": 6.52, "2023-02": 6.44, "2023-03": 5.66, "2023-04": 4.70, "2023-05": 4.31, "2023-06": 4.87,
    "2023-07": 7.44, "2023-08": 6.83, "2023-09": 5.02, "2023-10": 4.87, "2023-11": 5.55, "2023-12": 5.69,
    "2024-01": 5.10, "2024-02": 5.09, "2024-03": 4.85, "2024-04": 4.83, "2024-05": 4.75, "2024-06": 5.08,
    "2024-07": 3.54, "2024-08": 3.65, "2024-09": 5.49, "2024-10": 6.21, "2024-11": 5.48, "2024-12": 5.22,
}

ROBYN_URL = ("https://raw.githubusercontent.com/facebookexperimental/Robyn/main/"
             "python/src/robyn/tutorials/resources/dt_simulated_weekly.csv")

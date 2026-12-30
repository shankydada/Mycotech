# Real data in this folder

| File | What it is | Source and licence |
|---|---|---|
| `patna_weather_hourly.csv.gz` | Measured temperature and dew point at Patna airport, hourly, January 2015 to August 2025. Gaps up to six hours are filled in, longer ones are left empty. `measured` is 0 where a value was filled in | NOAA Integrated Surface Database, station 42492. US government open data. Made by `make_weather.py` |
| `office_recording.csv` | Measured temperature, humidity, CO₂ and light in one real **office** room, 2 to 18 February 2015, averaged to five minutes. It is not a mushroom room | Occupancy Detection, UCI Machine Learning Repository, L. Candanedo, [doi.org/10.24432/C5X01N](https://doi.org/10.24432/C5X01N), CC BY 4.0 |
| `oyster_house_recording.csv.gz` | Measured temperature, humidity, CO₂, light and outside air at a real **oyster mushroom house**, 7 September to 23 October 2026, in five-minute steps. House 17, Khon Rak Kaset Community Enterprise, Udon Thani, Thailand. It ran on timers, and on 22 and 23 October with the fans always on. About 3.4 days are missing. Made by `make_oyster_house.py`, which averages the two indoor sensors and puts readings on a five-minute grid | P. Tummu, S. Kamonkunanon, S. Nuanpeng, Mendeley Data, [doi.org/10.17632/tdk75rkc7y.1](https://doi.org/10.17632/tdk75rkc7y.1), CC BY 4.0 |

None of these rooms was controlled by our AI.

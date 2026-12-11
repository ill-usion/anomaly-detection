# Anomaly Detection

Detecting anomalies in weather data using z-score. 
It is performed by calculating the mean and standard 
deviation of the corresponding hour in the last N
days and using it to calculate the hour's z-score.
A large absolute score indicates a drastic weather change.

### Environment Variables
- `MEASUREMENT_DAYS`: How many days to consider.
- `LAST_HOURS`: Used to compute the z-score for the specified hours.
- `ABSZ_THRESHOLD`: Absolute z-score threshold that signals a change.
- `DATA_URL`: Weather data server url hosted under [weather-data-collector](https://github.com/ill-usion/weather-data-collector/tree/main/server).
- `WH_URL`: Discord webhook url for notifications.

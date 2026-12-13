import requests
import pandas as pd


'''
Fetches the latest weather data
'''
def fetch_data(endpoint: str, n: int):
    resp = requests.get(endpoint, params={'n': n})
    if not resp.ok:
        return None

    return resp.json()


'''
Cleans, averages and rounds the data
'''
def clean_data(raw: pd.DataFrame):
    # average the two temp readings
    raw["temp"] = (raw["temp1"] + raw["temp2"]) / 2
    raw = raw.drop(columns=["temp1", "temp2"])

    # convert, round timestamps and tz align
    raw["timestamp"] = pd.to_datetime(raw["timestamp"], unit='s')
    raw["timestamp"] = raw["timestamp"].dt.round('min')
    raw["timestamp"] = raw["timestamp"] + pd.Timedelta(4, "h")

    # drop timestamp-misaligned rows
    dup = raw[(raw["timestamp"].dt.minute % 10) != 0].index
    raw = raw.drop(index=dup, axis=0)

    # reassign index
    raw = raw.set_index("timestamp")

    return raw

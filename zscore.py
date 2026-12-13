import io
import os
import requests
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
from discord_webhook import DiscordWebhook, DiscordEmbed
from dotenv import load_dotenv

load_dotenv()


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


'''
Calculates the Z score for the past `h` hour
'''
def score_last(data: pd.DataFrame, h: int = 2):
    pasth = datetime.now() - timedelta(hours=h)

    hourly = data[(data.index.hour == pasth.hour) & \
                  (data.index.day != pasth.day) & \
                  (data.index.month != pasth.month)]
    cmp_data = data[
        (data.index.hour == pasth.hour) & \
        (data.index.day == pasth.day) & \
        (data.index.month == pasth.month)]

    if len(cmp_data) == 0:
        return None
    
    hmean = hourly.mean()
    hstd = hourly.std()

    lastz = (cmp_data - hmean) / hstd
    return pasth, lastz, hmean, hstd


'''
Posts the result plot to a webhook
'''
def post_results(wh_url: str, title: str, barplot: io.BytesIO(), fields: dict = {}):
    wh = DiscordWebhook(wh_url)
    wh.add_file(file=barplot, filename="plot.png")

    e = DiscordEmbed(title=title, description="Detected a drastic weather change", color="d3d3d3")
    e.set_timestamp()
    e.set_image(url="attachment://plot.png")

    for k, v in fields.items():
        e.add_embed_field(name=k, value=str(v))

    wh.add_embed(e)

    return wh.execute()


def main():
    days = int(os.getenv("MEASUREMENT_DAYS", 15))
    last_dh = int(os.getenv("LAST_HOURS", 2))
    absz_thresh = float(os.getenv("ABSZ_THRESHOLD", 2.5))
    DATA_URL = os.getenv("DATA_URL", None)
    WH_URL = os.getenv("WH_URL", None)
    DEBUG = os.getenv("DEBUG", False)

    if not DATA_URL:
        print("Error: no data url provided")
        return

    if not WH_URL and not DEBUG:
        print("Error: no webhook provided")
        return

    jdata = fetch_data(DATA_URL, days * 24 * 10)
    if not jdata:
        print("Error: cannot fetch data")
        return

    data = pd.DataFrame(jdata)
    data = clean_data(data)

    now = datetime.now()
    result = score_last(data, last_dh)

    if result is None:
        print(f"Error: no readings for the last hour {last_dh}.")
        return

    lh, z, mean, std = result

    zmed = z.median()
    fields = ["temp", "humidity", "pressure"]
    units = ["C", "%", "mb"]
    colors = ["tab:red", "tab:blue", "tab:green"]
    zmed = zmed[fields]
    mdiff = zmed * std[fields]

    if not DEBUG and (zmed.abs() < absz_thresh).all():
        now_fmt = now.strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{now_fmt}] No anomalies detected")
        return

    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(10, 10))
    fig.suptitle(f"Hour {lh.hour} Weather Comparison With The Last {days - 1} Days")

    bar1 = ax1.bar(["Temperature", "Humidity", "Pressure"], mdiff, color=colors)
    ax1.bar_label(bar1, labels=[f"{r[1]:.2f} {u}" for r, u in zip(mdiff.items(), units)], padding=3)
    ax1.set_title("Change in Measurement")
    ax1.set_xlabel("Measurement")
    ax1.set_ylabel("Amount")

    bar2 = ax2.bar(["Temperature", "Humidity", "Pressure"], zmed, color=colors)
    ax2.bar_label(bar2, fmt=lambda x: f"{x:.2f}", padding=3)
    ax2.set_title("Z Scores")
    ax2.set_xlabel("Measurement")
    ax2.set_ylabel("Z score")

    bar3 = ax3.bar(["Temperature", "Humidity", "Pressure"], mean[fields], color=colors)
    ax3.bar_label(bar3, labels=[f"{r[1]:.2f} {u}" for r, u in zip(mean[fields].items(), units)], padding=3)
    ax3.set_title("Mean")
    ax3.set_xlabel("Measurement")
    ax3.set_ylabel("Mean")

    bar4 = ax4.bar(["Temperature", "Humidity", "Pressure"], std[fields], color=colors)
    ax4.bar_label(bar4, fmt=lambda x: f"{x:.2f}", padding=3)
    ax4.set_title("Standard Deviation")
    ax4.set_xlabel("Measurement")
    ax4.set_ylabel("Std.")

    if not DEBUG:
        barplot = io.BytesIO()
        plt.savefig(barplot, format="png")
        barplot.seek(0)

        fields = {
            "Hour difference": last_dh,
            "Hour datetime": lh.strftime("%Y-%m-%d %H:00"),
            "|z| thresh": absz_thresh,
        }
        post_results(WH_URL, f"Hour {lh.hour}", barplot, fields)
    else:
        print(f"Target hour: {lh.strftime("%Y-%m-%d %H:00")}")

        print("\nZ scores:")
        print(zmed)

        print("\nPast days mean:")
        print(mean)

        print("\nStandard deviation:")
        print(std)

        plt.show()



if __name__ == "__main__":
    main()

"""Send readings from a Raspberry Pi to the live lab over MQTT.

    python -m mycobrain.live.sensor_node --broker 192.168.1.10          # SHT45 + SCD41 on I2C
    python -m mycobrain.live.sensor_node --broker 127.0.0.1 --fake      # made-up readings, to test the network

The I2C part uses Adafruit's drivers (pip install adafruit-circuitpython-sht4x adafruit-circuitpython-scd4x).
It has not been run on a real Pi yet: check the first readings against a reference meter."""
import argparse
import json
import math
import random
import time


def fake():
    t = time.time()/600
    return 23+math.sin(t)+random.gauss(0, .05), 88+2*math.cos(t)+random.gauss(0, .4), 760+60*math.sin(t/2)+random.gauss(0, 10)


def i2c():
    import adafruit_scd4x
    import adafruit_sht4x
    import board
    bus = board.I2C()
    air, gas = adafruit_sht4x.SHT4x(bus), adafruit_scd4x.SCD4X(bus)
    gas.start_periodic_measurement()

    def read():
        while not gas.data_ready:                  # a new CO2 value every five seconds
            time.sleep(.2)
        t, h = air.measurements
        return t, h, gas.CO2
    return read


def main():
    import os
    import paho.mqtt.client as mqtt
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--broker", required=True)
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--topic", default="mycotech/room1")
    p.add_argument("--every", type=float, default=15, help="seconds")
    p.add_argument("--count", type=int, default=0, help="stop after this many (0: never)")
    p.add_argument("--fake", action="store_true")
    a = p.parse_args()
    read = fake if a.fake else i2c()
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if os.environ.get("MQTT_USER"):
        c.username_pw_set(os.environ["MQTT_USER"], os.environ.get("MQTT_PASSWORD"))
    c.connect(a.broker, a.port)
    c.loop_start()
    n = 0
    while not a.count or n < a.count:
        t, h, co2 = read()
        c.publish(a.topic, json.dumps({"temperature": round(t, 2), "humidity": round(h, 2), "co2": round(co2)}), qos=1).wait_for_publish(10)
        n += 1
        time.sleep(a.every)
    c.disconnect()
    c.loop_stop()
    print("sent", n)


if __name__ == "__main__":
    main()

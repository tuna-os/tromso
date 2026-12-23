kind: stack
description: Hardware enablement packages for Tromso (fingerprint, sensors, mobile devices)

depends:
  # Fingerprint authentication
  # (upstream fprintd pulls the upstream libfprint)
  - kde-buildstream.bst:components/fprintd.bst

  # Android device USB access
  - kde-linux-deps/android-udev-rules.bst

  # Sensor support (accelerometer, auto-rotation)
  - kde-linux-deps/iio-sensor-proxy.bst

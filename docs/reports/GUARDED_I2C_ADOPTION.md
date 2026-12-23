# Choose the guarded EEPROM personality when STOP recovery is required

Compile the built-in guarded personality and check the resulting programming
image before loading it:

```sh
PYTHONPATH=tools python -m tripc programs/i2c_target_eeprom_guard.trw -o image.json
python scripts/check_guarded_i2c_image.py image.json
```

This optional gate compares the JSON payload with the current source's built-in
guarded image. It rejects the unguarded image and modified/custom images;
it does not change the loader or prove a device was loaded. Check against the
same pinned source used for qualification. Do not relabel the original
one-unit personality as fixed. The built-in guard addresses stale ACK across
the tested STOP/restart boundaries, not rollback of committed writes or
electrical I²C conformance. See [guard evidence](PHASE3_I2C_GUARD.md).

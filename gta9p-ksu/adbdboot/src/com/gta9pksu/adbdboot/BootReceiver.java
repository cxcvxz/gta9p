package com.gta9pksu.adbdboot;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.provider.Settings;

/**
 * Sets {@code adb_wifi_enabled} to 1 at boot.
 *
 * That is the "Wireless debugging" switch in Developer options. The root
 * chain needs adbd to reach the shell domain; without this switch adbd does
 * not start after a reboot.
 *
 * The Settings API is the only path that works with WRITE_SECURE_SETTINGS:
 * the {@code settings} CLI additionally requires INTERACT_ACROSS_USERS
 * (signature level).
 */
public class BootReceiver extends BroadcastReceiver {

    private static final String KEY = "adb_wifi_enabled";

    @Override
    public void onReceive(Context context, Intent intent) {
        try {
            boolean ok = Settings.Global.putInt(context.getContentResolver(), KEY, 1);
            android.util.Log.i("adbdboot", "boot: " + KEY + "=1 -> " + ok);
        } catch (Throwable t) {
            // Permission missing or provider refuses: no automatic adb this
            // boot, nothing else breaks.
            android.util.Log.w("adbdboot", "boot: setting failed", t);
        }
    }
}

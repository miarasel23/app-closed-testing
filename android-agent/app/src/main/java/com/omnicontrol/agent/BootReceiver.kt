package com.omnicontrol.agent

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/**
 * Automatically reconnects an already-authorized device when the phone boots
 * or when connectivity is restored, using the stored per-device token.
 */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val prefs = context.getSharedPreferences("omnicontrol", Context.MODE_PRIVATE)
        val wsUrl = prefs.getString("ws_url", null)
        if (!wsUrl.isNullOrEmpty()) {
            val svc = Intent(context, RemoteControlService::class.java).apply {
                action = RemoteControlService.ACTION_CONNECT
                putExtra(RemoteControlService.EXTRA_WS_URL, wsUrl)
            }
            context.startForegroundService(svc)
        }
    }
}

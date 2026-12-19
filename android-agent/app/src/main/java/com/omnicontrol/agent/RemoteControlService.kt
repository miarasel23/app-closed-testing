package com.omnicontrol.agent

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.os.BatteryManager
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.util.concurrent.TimeUnit

class RemoteControlService : Service() {

    companion object {
        const val ACTION_CONNECT = "com.omnicontrol.agent.CONNECT"
        const val ACTION_START_PROJECTION = "com.omnicontrol.agent.START_PROJECTION"
        const val EXTRA_WS_URL = "ws_url"
        const val EXTRA_RESULT_CODE = "result_code"
        const val EXTRA_RESULT_DATA = "result_data"
        private const val CHANNEL_ID = "omnicontrol_agent_channel"
    }

    private val client = OkHttpClient.Builder()
        .pingInterval(20, TimeUnit.SECONDS)
        .build()

    private var webSocket: WebSocket? = null
    private var wsUrl: String? = null
    private var screenCaptureManager: ScreenCaptureManager? = null
    private val serviceScope = CoroutineScope(Dispatchers.IO)
    private var telemetryJob: Job? = null
    private var shouldReconnect = true

    private val networkCallback = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) {
            if (shouldReconnect && webSocket == null && !wsUrl.isNullOrEmpty()) {
                connectWebSocket()
            }
        }
    }

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        startForeground(101, buildNotification("OmniControl Agent active"))
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        cm.registerDefaultNetworkCallback(networkCallback)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_CONNECT -> {
                wsUrl = intent.getStringExtra(EXTRA_WS_URL)
                    ?: getSharedPreferences("omnicontrol", Context.MODE_PRIVATE).getString("ws_url", null)
                shouldReconnect = true
                connectWebSocket()
            }
            ACTION_START_PROJECTION -> {
                val code = intent.getIntExtra(EXTRA_RESULT_CODE, -1)
                @Suppress("DEPRECATION")
                val data = intent.getParcelableExtra<Intent>(EXTRA_RESULT_DATA)
                if (code != -1 && data != null) {
                    screenCaptureManager?.stop()
                    screenCaptureManager = ScreenCaptureManager(this, code, data) { frameB64, w, h ->
                        val frameMsg = JSONObject().apply {
                            put("type", "screen_frame")
                            put("frame_b64", frameB64)
                            put("width", w)
                            put("height", h)
                        }
                        webSocket?.send(frameMsg.toString())
                    }
                    screenCaptureManager?.start()
                }
            }
        }
        return START_STICKY
    }

    private fun connectWebSocket() {
        val url = wsUrl ?: return
        webSocket?.cancel()
        val req = Request.Builder().url(url).build()
        webSocket = client.newWebSocket(req, object : WebSocketListener() {
            override fun onOpen(ws: WebSocket, response: Response) {
                startTelemetryLoop(ws)
            }

            override fun onMessage(ws: WebSocket, text: String) {
                handleServerMessage(ws, text)
            }

            override fun onClosed(ws: WebSocket, code: Int, reason: String) {
                webSocket = null
                if (code == 4003) shouldReconnect = false // Revoked by operator
                scheduleReconnect()
            }

            override fun onFailure(ws: WebSocket, t: Throwable, response: Response?) {
                webSocket = null
                scheduleReconnect()
            }
        })
    }

    private fun scheduleReconnect() {
        if (!shouldReconnect) return
        serviceScope.launch {
            delay(5000)
            if (shouldReconnect && webSocket == null) {
                connectWebSocket()
            }
        }
    }

    private fun startTelemetryLoop(ws: WebSocket) {
        telemetryJob?.cancel()
        telemetryJob = serviceScope.launch {
            while (isActive) {
                val bm = getSystemService(Context.BATTERY_SERVICE) as BatteryManager
                val battery = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
                val msg = JSONObject().apply {
                    put("type", "telemetry")
                    put("battery_level", battery)
                    put("network_type", currentNetworkType())
                    put("accessibility_enabled", RemoteInputAccessibilityService.instance != null)
                    put("screen_capture_granted", screenCaptureManager != null)
                }
                ws.send(msg.toString())
                delay(15000)
            }
        }
    }

    private fun handleServerMessage(ws: WebSocket, raw: String) {
        val msg = JSONObject(raw)
        when (msg.optString("type")) {
            "disconnect" -> {
                shouldReconnect = false
                stopSelf()
            }
            "command" -> {
                val cmdId = msg.optInt("command_id", -1)
                val action = msg.optString("action_type")
                val payload = msg.optJSONObject("payload") ?: JSONObject()
                var ok = true
                var detail = "Executed"

                val a11y = RemoteInputAccessibilityService.instance
                when (action) {
                    "tap" -> {
                        if (a11y != null) {
                            a11y.performNormalizedTap(
                                payload.optDouble("x_norm", 0.5).toFloat(),
                                payload.optDouble("y_norm", 0.5).toFloat()
                            )
                        } else {
                            ok = false; detail = "Accessibility Service not enabled"
                        }
                    }
                    "swipe" -> {
                        if (a11y != null) {
                            a11y.performDirectionalSwipe(payload.optString("direction", "up"))
                        } else {
                            ok = false; detail = "Accessibility Service not enabled"
                        }
                    }
                    "text" -> {
                        if (a11y != null) {
                            a11y.inputText(payload.optString("text", ""))
                        } else {
                            ok = false; detail = "Accessibility Service not enabled"
                        }
                    }
                    "back" -> a11y?.performGlobalNav("back")
                    "home" -> a11y?.performGlobalNav("home")
                    "recents" -> a11y?.performGlobalNav("recents")
                    "launch_app" -> {
                        val pkg = payload.optString("package_name")
                        val launchIntent = packageManager.getLaunchIntentForPackage(pkg)
                        if (launchIntent != null) {
                            launchIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                            startActivity(launchIntent)
                        } else {
                            ok = false; detail = "Package not found: $pkg"
                        }
                    }
                    "clipboard" -> {
                        val cb = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                        cb.setPrimaryClip(ClipData.newPlainText("OmniControl", payload.optString("text", "")))
                    }
                }

                val ack = JSONObject().apply {
                    put("type", "command_ack")
                    if (cmdId != -1) put("command_id", cmdId)
                    put("success", ok)
                    put("detail", detail)
                }
                ws.send(ack.toString())
            }
        }
    }

    private fun currentNetworkType(): String {
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val caps = cm.getNetworkCapabilities(cm.activeNetwork) ?: return "offline"
        return when {
            caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "wifi"
            caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "cellular"
            else -> "other"
        }
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val ch = NotificationChannel(CHANNEL_ID, "OmniControl Remote Session", NotificationManager.IMPORTANCE_LOW)
            getSystemService(NotificationManager::class.java).createNotificationChannel(ch)
        }
    }

    private fun buildNotification(content: String): Notification =
        NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("OmniControl Agent")
            .setContentText(content)
            .setSmallIcon(android.R.drawable.ic_menu_share)
            .setOngoing(true)
            .build()

    override fun onDestroy() {
        shouldReconnect = false
        telemetryJob?.cancel()
        screenCaptureManager?.stop()
        webSocket?.close(1000, "Service stopped")
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}

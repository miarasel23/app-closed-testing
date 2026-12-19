package com.omnicontrol.agent

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.os.BatteryManager
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.util.DisplayMetrics
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.UUID

class MainActivity : AppCompatActivity() {

    private val client = OkHttpClient()
    private lateinit var statusText: TextView

    private val qrScanLauncher = registerForActivityResult(ScanContract()) { result ->
        val raw = result.contents ?: return@registerForActivityResult
        try {
            if (raw.startsWith("http://") || raw.startsWith("https://")) {
                val uri = android.net.Uri.parse(raw)
                val server = uri.getQueryParameter("server")?.trim()?.trimEnd('/') ?: ""
                val code = uri.getQueryParameter("code")?.trim() ?: ""
                if (server.isNotEmpty() && code.isNotEmpty()) {
                    pairAndConnect(server, code)
                    return@registerForActivityResult
                }
            }
            val obj = JSONObject(raw)
            val server = obj.getString("server").trim().trimEnd('/')
            val code = obj.getString("pairing_code").trim()
            pairAndConnect(server, code)
        } catch (e: Exception) {
            Toast.makeText(this, "Invalid OmniControl QR code", Toast.LENGTH_SHORT).show()
        }
    }

    private val screenCaptureLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK && result.data != null) {
            val intent = Intent(this, RemoteControlService::class.java).apply {
                action = RemoteControlService.ACTION_START_PROJECTION
                putExtra(RemoteControlService.EXTRA_RESULT_CODE, result.resultCode)
                putExtra(RemoteControlService.EXTRA_RESULT_DATA, result.data)
            }
            startForegroundService(intent)
            Toast.makeText(this, "Screen streaming authorized", Toast.LENGTH_SHORT).show()
        } else {
            Toast.makeText(this, "Screen streaming denied by user", Toast.LENGTH_SHORT).show()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        statusText = findViewById(R.id.statusText)
        val scanQrBtn = findViewById<Button>(R.id.scanQrBtn)
        val serverUrlInput = findViewById<EditText>(R.id.serverUrlInput)
        val pairingCodeInput = findViewById<EditText>(R.id.pairingCodeInput)
        val pairConnectBtn = findViewById<Button>(R.id.pairConnectBtn)
        val accessibilityBtn = findViewById<Button>(R.id.enableAccessibilityBtn)
        val screenShareBtn = findViewById<Button>(R.id.enableScreenShareBtn)
        val disconnectBtn = findViewById<Button>(R.id.disconnectBtn)

        val prefs = getSharedPreferences("omnicontrol", Context.MODE_PRIVATE)
        serverUrlInput.setText(prefs.getString("server_url", "http://192.168.0.100:8000"))

        val savedWsUrl = prefs.getString("ws_url", null)
        if (!savedWsUrl.isNullOrEmpty()) {
            statusText.text = "Status: Authorized — Auto-connecting..."
            val svcIntent = Intent(this, RemoteControlService::class.java).apply {
                action = RemoteControlService.ACTION_CONNECT
                putExtra(RemoteControlService.EXTRA_WS_URL, savedWsUrl)
            }
            startForegroundService(svcIntent)
        }

        scanQrBtn.setOnClickListener {
            val opts = ScanOptions().apply {
                setDesiredBarcodeFormats(ScanOptions.QR_CODE)
                setPrompt("Scan OmniControl QR Code")
                setBeepEnabled(true)
            }
            qrScanLauncher.launch(opts)
        }

        pairConnectBtn.setOnClickListener {
            val serverUrl = serverUrlInput.text.toString().trim().trimEnd('/')
            val code = pairingCodeInput.text.toString().trim()
            if (serverUrl.isEmpty() || code.isEmpty()) {
                Toast.makeText(this, "Enter Server URL and 6-digit Pairing Code", Toast.LENGTH_SHORT).show()
                return@setOnClickListener
            }
            pairAndConnect(serverUrl, code)
        }

        accessibilityBtn.setOnClickListener {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }

        screenShareBtn.setOnClickListener {
            val mgr = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
            screenCaptureLauncher.launch(mgr.createScreenCaptureIntent())
        }

        disconnectBtn.setOnClickListener {
            stopService(Intent(this, RemoteControlService::class.java))
            statusText.text = "Status: Disconnected"
        }
    }

    private fun pairAndConnect(serverUrl: String, code: String) {
        val prefs = getSharedPreferences("omnicontrol", Context.MODE_PRIVATE)
        val deviceUid = prefs.getString("device_uid", null) ?: "android-${UUID.randomUUID().toString().take(12)}"
        prefs.edit().putString("server_url", serverUrl).putString("device_uid", deviceUid).apply()

        val metrics = DisplayMetrics()
        @Suppress("DEPRECATION")
        windowManager.defaultDisplay.getRealMetrics(metrics)
        val bm = getSystemService(Context.BATTERY_SERVICE) as BatteryManager
        val battery = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)

        val bodyJson = JSONObject().apply {
            put("pairing_code", code)
            put("device_uid", deviceUid)
            put("device_name", "${Build.MANUFACTURER} ${Build.MODEL}")
            put("device_type", "android")
            put("model", Build.MODEL)
            put("os_version", "Android ${Build.VERSION.RELEASE}")
            put("network_type", "wifi")
            put("screen_width", metrics.widthPixels)
            put("screen_height", metrics.heightPixels)
            put("battery_level", battery)
            put("accessibility_enabled", RemoteInputAccessibilityService.instance != null)
            put("screen_capture_granted", false)
        }

        CoroutineScope(Dispatchers.IO).launch {
            try {
                val req = Request.Builder()
                    .url("$serverUrl/api/pairing/authorize")
                    .post(bodyJson.toString().toRequestBody("application/json".toMediaType()))
                    .build()
                client.newCall(req).execute().use { resp ->
                    val respText = resp.body?.string() ?: ""
                    if (!resp.isSuccessful) {
                        withContext(Dispatchers.Main) {
                            statusText.text = "Pairing failed: $respText"
                        }
                        return@use
                    }
                    val json = JSONObject(respText)
                    val wsUrl = json.getString("ws_url")
                    val token = json.getString("device_token")
                    prefs.edit().putString("ws_url", wsUrl).putString("device_token", token).apply()

                    withContext(Dispatchers.Main) {
                        statusText.text = "Status: Authorized & Connecting..."
                        val svcIntent = Intent(this@MainActivity, RemoteControlService::class.java).apply {
                            action = RemoteControlService.ACTION_CONNECT
                            putExtra(RemoteControlService.EXTRA_WS_URL, wsUrl)
                        }
                        startForegroundService(svcIntent)
                    }
                }
            } catch (e: Exception) {
                withContext(Dispatchers.Main) {
                    statusText.text = "Connection error: ${e.message}"
                }
            }
        }
    }
}

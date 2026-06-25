package com.example.smsnat

import android.app.Service
import android.content.Context
import android.content.Intent
import android.net.wifi.WifiManager
import android.os.BatteryManager
import android.os.IBinder
import android.os.Handler
import android.os.Looper
import android.util.Log
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.UUID

class HeartbeatService : Service() {

    private val handler = Handler(Looper.getMainLooper())
    private var gatewayUrl: String? = null
    private val INTERVAL = 30000L // 30 seconds

    private val heartbeatRunnable = object : Runnable {
        override fun run() {
            sendHeartbeat()
            handler.postDelayed(this, INTERVAL)
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        startForegroundService()
        
        val prefs = getSharedPreferences("sms_nat_prefs", Context.MODE_PRIVATE)
        gatewayUrl = prefs.getString("gateway_url", null)

        if (gatewayUrl != null) {
            Log.d("HeartbeatService", "Starting heartbeat to $gatewayUrl")
            handler.post(heartbeatRunnable)
        } else {
            stopSelf()
        }
        return START_STICKY
    }
    
    private fun startForegroundService() {
        val channelId = "SmsGatewayChannel"
        val channelName = "SMS Gateway Service"
        
        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) {
            val channel = android.app.NotificationChannel(
                channelId, channelName, android.app.NotificationManager.IMPORTANCE_LOW
            )
            val manager = getSystemService(android.app.NotificationManager::class.java)
            manager.createNotificationChannel(channel)
        }

        val notification = androidx.core.app.NotificationCompat.Builder(this, channelId)
            .setContentTitle("SMS Gateway Active")
            .setContentText("Listening for SMS & maintaining connection...")
            .setSmallIcon(android.R.drawable.ic_dialog_email)
            .build()

        startForeground(1, notification)
    }

    private fun sendHeartbeat() {
        if (gatewayUrl == null) return

        CoroutineScope(Dispatchers.IO).launch {
            try {
                val ipAddress = getIpAddress()
                val batteryLevel = getBatteryLevel()
                
                // Get or create unique ID
                val prefs = getSharedPreferences("sms_nat_prefs", Context.MODE_PRIVATE)
                var androidId = prefs.getString("android_id", null)
                if (androidId == null) {
                    androidId = UUID.randomUUID().toString()
                    prefs.edit().putString("android_id", androidId).apply()
                }

                val retrofit = Retrofit.Builder()
                    .baseUrl(gatewayUrl!!)
                    .addConverterFactory(GsonConverterFactory.create())
                    .build()

                val service = retrofit.create(GatewayService::class.java)
                val request = HeartbeatRequest(
                    android_id = androidId!!,
                    host_ip = ipAddress,
                    port = 8081,
                    battery_level = batteryLevel
                )

                service.sendHeartbeat(request)
                Log.d("HeartbeatService", "Heartbeat sent: $ipAddress")
                updateNotification(true)
                sendBroadcast(true)

            } catch (e: Exception) {
                Log.e("HeartbeatService", "Error sending heartbeat", e)
                updateNotification(false)
                sendBroadcast(false)
            }
        }
    }
    
    private fun updateNotification(isConnected: Boolean) {
        val channelId = "SmsGatewayChannel"
        val statusText = if (isConnected) "Connected" else "Disconnected - Retrying..."
        // Use a different icon or text style if possible, but text is key
        
        val notification = androidx.core.app.NotificationCompat.Builder(this, channelId)
            .setContentTitle("SMS Gateway Active")
            .setContentText(statusText)
            .setSmallIcon(if (isConnected) android.R.drawable.presence_online else android.R.drawable.presence_offline)
            .setOngoing(true)
            .build()

        val manager = getSystemService(android.app.NotificationManager::class.java)
        manager.notify(1, notification)
    }

    private fun sendBroadcast(isConnected: Boolean) {
        val intent = Intent("com.example.smsnat.CONNECTION_STATUS")
        intent.putExtra("is_connected", isConnected)
        intent.setPackage(packageName)
        sendBroadcast(intent)
    }

    private fun getIpAddress(): String {
        val wifiManager = applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
        val ipAddress = wifiManager.connectionInfo.ipAddress
        return String.format(
            "%d.%d.%d.%d",
            (ipAddress and 0xff),
            (ipAddress shr 8 and 0xff),
            (ipAddress shr 16 and 0xff),
            (ipAddress shr 24 and 0xff)
        )
    }

    private fun getBatteryLevel(): Int {
        val batteryManager = getSystemService(Context.BATTERY_SERVICE) as BatteryManager
        return batteryManager.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
    }

    override fun onBind(intent: Intent?): IBinder? = null
    
    override fun onDestroy() {
        handler.removeCallbacks(heartbeatRunnable)
        super.onDestroy()
    }
}

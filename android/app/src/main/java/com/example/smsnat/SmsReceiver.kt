package com.example.smsnat

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.provider.Telephony
import android.util.Log
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

class SmsReceiver : BroadcastReceiver() {
    private val TAG = "SmsReceiver"
    
    // In a real app, this would be injected or retrieved from preferences
    private val GATEWAY_URL = "http://192.168.1.50:8080" 

    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Telephony.Sms.Intents.SMS_RECEIVED_ACTION) {
            val messages = Telephony.Sms.Intents.getMessagesFromIntent(intent)
            for (message in messages) {
                val from = message.originatingAddress ?: "Unknown"
                val body = message.messageBody
                Log.d(TAG, "SMS received from $from: $body")
                
                forwardToGateway(context, from, body)
            }
        }
    }

    private fun forwardToGateway(context: Context, from: String, body: String) {
        val prefs = context.getSharedPreferences("sms_nat_prefs", 0)
        val gatewayUrl = prefs.getString("gateway_url", "http://192.168.1.50:8080") ?: "http://192.168.1.50:8080"

        val retrofit = Retrofit.Builder()
            .baseUrl(gatewayUrl)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
        
        val service = retrofit.create(GatewayService::class.java)
        
        CoroutineScope(Dispatchers.IO).launch {
            try {
                val request = SmsInboundRequest(
                    from_msisdn = from,
                    to_msisdn = "+33100000000", // Should be the phone's number
                    message = body
                )
                val response = service.notifyInboundSms(request)
                if (response.isSuccessful) {
                    Log.d(TAG, "Successfully forwarded to Gateway: ${response.body()}")
                } else {
                    Log.e(TAG, "Error forwarding to Gateway: ${response.code()}")
                }
            } catch (e: Exception) {
                Log.e(TAG, "Exception forwarding to Gateway", e)
            }
        }
    }
}

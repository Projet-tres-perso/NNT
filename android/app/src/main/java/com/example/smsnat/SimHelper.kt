package com.example.smsnat

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.telephony.SmsManager
import android.telephony.SubscriptionManager
import android.telephony.SubscriptionInfo
import android.util.Log
import androidx.core.app.ActivityCompat

data class SimInfo(
    val subscriptionId: Int,
    val displayName: String,
    val slotIndex: Int,
    val carrierName: String
)

object SimHelper {
    private const val TAG = "SimHelper"

    fun getActiveSims(context: Context): List<SimInfo> {
        val simList = mutableListOf<SimInfo>()
        if (ActivityCompat.checkSelfPermission(context, Manifest.permission.READ_PHONE_STATE) != PackageManager.PERMISSION_GRANTED) {
            return simList
        }

        val subscriptionManager = context.getSystemService(Context.TELEPHONY_SUBSCRIPTION_SERVICE) as SubscriptionManager
        val activeSubscriptionInfoList = subscriptionManager.activeSubscriptionInfoList

        if (activeSubscriptionInfoList != null) {
            for (subscriptionInfo in activeSubscriptionInfoList) {
                simList.add(
                    SimInfo(
                        subscriptionId = subscriptionInfo.subscriptionId,
                        displayName = subscriptionInfo.displayName.toString(),
                        slotIndex = subscriptionInfo.simSlotIndex,
                        carrierName = subscriptionInfo.carrierName.toString()
                    )
                )
            }
        }
        return simList
    }

    fun sendSms(context: Context, dest: String, msg: String): Boolean {
        return try {
            val prefs = context.getSharedPreferences("sms_nat_prefs", Context.MODE_PRIVATE)
            val subId = prefs.getInt("preferred_sim_id", -1)

            val smsManager = if (subId != -1 && Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP_MR1) {
                Log.d(TAG, "Sending SMS via Subscription ID: $subId")
                SmsManager.getSmsManagerForSubscriptionId(subId)
            } else {
                Log.d(TAG, "Sending SMS via Default SmsManager")
                SmsManager.getDefault()
            }

            val parts = smsManager.divideMessage(msg)
            if (parts.size > 1) {
                Log.d(TAG, "Sending Multipart SMS (${parts.size} parts)")
                smsManager.sendMultipartTextMessage(dest, null, parts, null, null)
            } else {
                Log.d(TAG, "Sending Single SMS")
                smsManager.sendTextMessage(dest, null, msg, null, null)
            }
            true
        } catch (e: Exception) {
            Log.e(TAG, "Error sending SMS", e)
            false
        }
    }
}

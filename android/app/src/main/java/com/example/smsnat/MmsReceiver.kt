package com.example.smsnat

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

class MmsReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context?, intent: Intent?) {
        // MMS handling is not required for this project, but the receiver is mandatory for the Default SMS App role.
    }
}

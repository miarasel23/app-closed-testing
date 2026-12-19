package com.omnicontrol.agent

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.Path
import android.os.Bundle
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo

class RemoteInputAccessibilityService : AccessibilityService() {

    companion object {
        var instance: RemoteInputAccessibilityService? = null
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {}

    override fun onInterrupt() {}

    override fun onDestroy() {
        instance = null
        super.onDestroy()
    }

    fun performNormalizedTap(xNorm: Float, yNorm: Float) {
        val dm = resources.displayMetrics
        val x = (xNorm.coerceIn(0f, 1f)) * dm.widthPixels
        val y = (yNorm.coerceIn(0f, 1f)) * dm.heightPixels
        val path = Path().apply { moveTo(x, y) }
        val stroke = GestureDescription.StrokeDescription(path, 0, 50)
        dispatchGesture(GestureDescription.Builder().addStroke(stroke).build(), null, null)
    }

    fun performDirectionalSwipe(direction: String) {
        val dm = resources.displayMetrics
        val cx = dm.widthPixels / 2f
        val cy = dm.heightPixels / 2f
        val path = Path().apply {
            when (direction) {
                "up" -> { moveTo(cx, dm.heightPixels * 0.75f); lineTo(cx, dm.heightPixels * 0.25f) }
                "down" -> { moveTo(cx, dm.heightPixels * 0.25f); lineTo(cx, dm.heightPixels * 0.75f) }
                "left" -> { moveTo(dm.widthPixels * 0.8f, cy); lineTo(dm.widthPixels * 0.2f, cy) }
                "right" -> { moveTo(dm.widthPixels * 0.2f, cy); lineTo(dm.widthPixels * 0.8f, cy) }
                else -> { moveTo(cx, dm.heightPixels * 0.7f); lineTo(cx, dm.heightPixels * 0.3f) }
            }
        }
        val stroke = GestureDescription.StrokeDescription(path, 0, 300)
        dispatchGesture(GestureDescription.Builder().addStroke(stroke).build(), null, null)
    }

    fun inputText(text: String) {
        val root = rootInActiveWindow ?: return
        val focused = root.findFocus(AccessibilityNodeInfo.FOCUS_INPUT) ?: return
        val args = Bundle().apply {
            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text)
        }
        focused.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)
    }

    fun performGlobalNav(nav: String) {
        when (nav) {
            "back" -> performGlobalAction(GLOBAL_ACTION_BACK)
            "home" -> performGlobalAction(GLOBAL_ACTION_HOME)
            "recents" -> performGlobalAction(GLOBAL_ACTION_RECENTS)
        }
    }
}

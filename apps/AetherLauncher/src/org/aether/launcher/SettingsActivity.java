/*
 * SPDX-License-Identifier: Apache-2.0
 * AETHER Home settings. These preferences affect the launcher only.
 */
package org.aether.launcher;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.graphics.Insets;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;
import android.content.SharedPreferences;
import android.content.Intent;
import android.content.ActivityNotFoundException;
import android.provider.Settings;

public final class SettingsActivity extends Activity {
    private static final int BG = Color.rgb(244, 245, 250);
    private static final int INK = Color.rgb(31, 34, 48);
    private static final int MUTED = Color.rgb(116, 120, 137);
    private static final int ACCENT = Color.rgb(104, 119, 232);
    private SharedPreferences preferences;

    private int dp(float value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }

    private TextView text(String value, float size, int color, boolean bold) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(color);
        if (bold) view.setTypeface(Typeface.create("sans-serif", Typeface.BOLD));
        return view;
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setDecorFitsSystemWindows(false);
        getWindow().setStatusBarColor(Color.TRANSPARENT);
        getWindow().setNavigationBarColor(Color.TRANSPARENT);
        getWindow().setNavigationBarContrastEnforced(false);
        WindowInsetsController insetsController = getWindow().getInsetsController();
        if (insetsController != null) {
            insetsController.setSystemBarsAppearance(
                    WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                            | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS,
                    WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                            | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS);
        }
        preferences = getSharedPreferences("aether_home", MODE_PRIVATE);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(22), dp(24), dp(22), dp(18));
        root.setBackgroundColor(BG);
        root.setOnApplyWindowInsetsListener((view, windowInsets) -> {
            Insets safeInsets = windowInsets.getInsets(
                    WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
            view.setPadding(dp(22) + safeInsets.left, dp(24) + safeInsets.top,
                    dp(22) + safeInsets.right, dp(18) + safeInsets.bottom);
            return windowInsets;
        });

        TextView eyebrow = text("A E T H E R  /  HOME", 11, ACCENT, true);
        eyebrow.setLetterSpacing(0.12f);
        root.addView(eyebrow);

        TextView heading = text("Home settings", 29, INK, true);
        LinearLayout.LayoutParams headingParams =
                new LinearLayout.LayoutParams(-1, -2);
        headingParams.topMargin = dp(10);
        root.addView(heading, headingParams);

        TextView subtitle = text("Make your home screen feel right.", 14, MUTED, false);
        LinearLayout.LayoutParams subtitleParams =
                new LinearLayout.LayoutParams(-1, -2);
        subtitleParams.topMargin = dp(4);
        root.addView(subtitle, subtitleParams);

        ScrollView scroll = new ScrollView(this);
        LinearLayout.LayoutParams scrollParams =
                new LinearLayout.LayoutParams(-1, 0, 1f);
        scrollParams.topMargin = dp(24);
        root.addView(scroll, scrollParams);

        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(content, new ScrollView.LayoutParams(-1, -2));

        addSection(content, "Home app");
        TextView defaultHome = text("Choose default Home app", 14, ACCENT, true);
        defaultHome.setGravity(Gravity.CENTER);
        defaultHome.setMinimumHeight(dp(48));
        defaultHome.setPadding(dp(16), dp(12), dp(16), dp(12));
        GradientDrawable homeBackground = new GradientDrawable();
        homeBackground.setColor(Color.argb(218, 255, 255, 255));
        homeBackground.setCornerRadius(dp(18));
        homeBackground.setStroke(dp(1), Color.rgb(225, 228, 239));
        defaultHome.setBackground(homeBackground);
        defaultHome.setContentDescription("Open Android default Home app settings");
        defaultHome.setOnClickListener(view -> {
            try {
                startActivity(new Intent(Settings.ACTION_HOME_SETTINGS));
            } catch (ActivityNotFoundException | SecurityException error) {
                Toast.makeText(this, "Home app settings are unavailable", Toast.LENGTH_SHORT).show();
            }
        });
        content.addView(defaultHome);

        addSection(content, "Display");
        addSwitch(content, "Show clock", "Display the live clock on the home screen.",
                "show_clock", true);
        addSwitch(content, "Show app labels", "Show names below app icons.",
                "show_app_labels", true);
        addSwitch(content, "Translucent surfaces", "Use the glass-inspired search and dock surfaces.",
                "translucent_surfaces", true);

        addSection(content, "Home layout");
        addLayout(content, "Simple", "Spacious 4-column grid", "simple");
        addLayout(content, "Balanced", "5-column grid", "balanced");
        addLayout(content, "Dense", "Compact 5-column grid", "dense");

        TextView reset = text("Reset Home settings", 14, ACCENT, true);
        reset.setGravity(Gravity.CENTER);
        reset.setMinimumHeight(dp(48));
        reset.setPadding(dp(16), dp(15), dp(16), dp(15));
        GradientDrawable resetBackground = new GradientDrawable();
        resetBackground.setColor(Color.argb(190, 255, 255, 255));
        resetBackground.setCornerRadius(dp(18));
        resetBackground.setStroke(dp(1), Color.rgb(225, 228, 239));
        reset.setBackground(resetBackground);
        reset.setOnClickListener(view -> {
            preferences.edit()
                    .remove("show_clock")
                    .remove("show_app_labels")
                    .remove("translucent_surfaces")
                    .remove("home_layout")
                    .remove("selected_category")
                    .remove("app_grid_order")
                    .apply();
            Toast.makeText(this, "Home settings reset", Toast.LENGTH_SHORT).show();
            recreate();
        });
        LinearLayout.LayoutParams resetParams =
                new LinearLayout.LayoutParams(-1, -2);
        resetParams.topMargin = dp(22);
        content.addView(reset, resetParams);

        TextView note = text("These options customize AETHER Home only. They do not change Android system-wide settings.",
                12, MUTED, false);
        note.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams noteParams =
                new LinearLayout.LayoutParams(-1, -2);
        noteParams.topMargin = dp(16);
        content.addView(note, noteParams);

        setContentView(root);
    }

    private void addSection(LinearLayout parent, String name) {
        TextView section = text(name, 17, INK, true);
        LinearLayout.LayoutParams params =
                new LinearLayout.LayoutParams(-1, -2);
        params.topMargin = dp(16);
        params.bottomMargin = dp(10);
        parent.addView(section, params);
    }

    private void addSwitch(LinearLayout parent, String title, String description,
                           String key, boolean defaultValue) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(dp(14), dp(12), dp(12), dp(12));
        GradientDrawable background = new GradientDrawable();
        background.setColor(Color.argb(218, 255, 255, 255));
        background.setCornerRadius(dp(18));
        background.setStroke(dp(1), Color.rgb(230, 232, 240));
        row.setBackground(background);

        LinearLayout labels = new LinearLayout(this);
        labels.setOrientation(LinearLayout.VERTICAL);
        labels.addView(text(title, 14, INK, true));
        TextView detail = text(description, 12, MUTED, false);
        LinearLayout.LayoutParams detailParams =
                new LinearLayout.LayoutParams(-1, -2);
        detailParams.topMargin = dp(3);
        labels.addView(detail, detailParams);
        row.addView(labels, new LinearLayout.LayoutParams(0, -2, 1f));

        Switch toggle = new Switch(this);
        toggle.setChecked(preferences.getBoolean(key, defaultValue));
        toggle.setContentDescription(title + ". " + description);
        toggle.setOnCheckedChangeListener((button, checked) ->
                preferences.edit().putBoolean(key, checked).apply());
        row.addView(toggle);

        LinearLayout.LayoutParams params =
                new LinearLayout.LayoutParams(-1, -2);
        params.bottomMargin = dp(8);
        parent.addView(row, params);
    }

    private void addLayout(LinearLayout parent, String title, String detail, String value) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.VERTICAL);
        row.setPadding(dp(14), dp(12), dp(14), dp(12));
        GradientDrawable background = new GradientDrawable();
        background.setColor(Color.argb(218, 255, 255, 255));
        background.setCornerRadius(dp(18));
        boolean selected = value.equals(preferences.getString("home_layout", "simple"));
        background.setStroke(dp(selected ? 2 : 1),
                selected ? ACCENT : Color.rgb(230, 232, 240));
        row.setBackground(background);
        row.setContentDescription(title + " " + detail + (selected ? ", selected" : ""));
        row.setFocusable(true);
        row.addView(text(title, 14, selected ? ACCENT : INK, true));
        TextView description = text(detail, 12, MUTED, false);
        LinearLayout.LayoutParams descParams =
                new LinearLayout.LayoutParams(-1, -2);
        descParams.topMargin = dp(3);
        row.addView(description, descParams);
        row.setOnClickListener(view -> {
            preferences.edit().putString("home_layout", value).apply();
            recreate();
        });
        LinearLayout.LayoutParams params =
                new LinearLayout.LayoutParams(-1, -2);
        params.bottomMargin = dp(8);
        parent.addView(row, params);
    }
}

/*
 * SPDX-License-Identifier: Apache-2.0
 *
 * AETHER Home — initial functional launcher foundation.
 * App discovery is restricted to launcher activities; no QUERY_ALL_PACKAGES permission.
 */
package org.aether.launcher;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.GridLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

public final class HomeActivity extends Activity {
    private static final int BG = Color.rgb(244, 245, 250);
    private static final int INK = Color.rgb(31, 34, 48);
    private static final int MUTED = Color.rgb(116, 120, 137);
    private static final int ACCENT = Color.rgb(104, 119, 232);

    private final List<AppEntry> apps = new ArrayList<>();
    private LinearLayout root;
    private GridLayout grid;
    private EditText search;

    private static final class AppEntry {
        final String label;
        final String packageName;
        final String className;
        final Drawable icon;

        AppEntry(String label, String packageName, String className, Drawable icon) {
            this.label = label;
            this.packageName = packageName;
            this.className = className;
            this.icon = icon;
        }
    }

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
                        | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        buildShell();
    }

    @Override
    protected void onResume() {
        super.onResume();
        loadApps();
        renderApps(search == null ? "" : search.getText().toString());
    }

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

    private void buildShell() {
        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(20), dp(24), dp(20), dp(12));
        root.setBackgroundColor(BG);

        TextView eyebrow = text("A E T H E R", 11, ACCENT, true);
        eyebrow.setLetterSpacing(0.18f);
        root.addView(eyebrow);

        TextView heading = text("Good day.", 30, INK, true);
        LinearLayout.LayoutParams headingParams =
                new LinearLayout.LayoutParams(-1, -2);
        headingParams.topMargin = dp(8);
        root.addView(heading, headingParams);

        TextView subtitle = text("Your space, at a glance.", 14, MUTED, false);
        LinearLayout.LayoutParams subParams =
                new LinearLayout.LayoutParams(-1, -2);
        subParams.topMargin = dp(3);
        root.addView(subtitle, subParams);

        search = new EditText(this);
        search.setSingleLine(true);
        search.setTextSize(15);
        search.setHint(getString(R.string.search_hint));
        search.setHintTextColor(MUTED);
        search.setTextColor(INK);
        search.setPadding(dp(16), 0, dp(16), 0);
        search.setBackgroundTintList(android.content.res.ColorStateList.valueOf(ACCENT));
        LinearLayout.LayoutParams searchParams =
                new LinearLayout.LayoutParams(-1, dp(50));
        searchParams.topMargin = dp(22);
        root.addView(search, searchParams);

        ScrollView scroll = new ScrollView(this);
        scroll.setClipToPadding(false);
        LinearLayout.LayoutParams scrollParams =
                new LinearLayout.LayoutParams(-1, 0, 1f);
        scrollParams.topMargin = dp(18);
        root.addView(scroll, scrollParams);

        grid = new GridLayout(this);
        grid.setColumnCount(4);
        grid.setUseDefaultMargins(false);
        scroll.addView(grid, new ScrollView.LayoutParams(-1, -2));

        search.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {
                renderApps(s.toString());
            }
            @Override public void afterTextChanged(Editable e) {}
        });
        setContentView(root);
    }

    private void loadApps() {
        apps.clear();
        Intent query = new Intent(Intent.ACTION_MAIN);
        query.addCategory(Intent.CATEGORY_LAUNCHER);
        PackageManager pm = getPackageManager();
        List<ResolveInfo> matches = pm.queryIntentActivities(query, 0);
        for (ResolveInfo info : matches) {
            if (info.activityInfo == null
                    || getPackageName().equals(info.activityInfo.packageName)) continue;
            CharSequence label = info.loadLabel(pm);
            apps.add(new AppEntry(
                    label == null ? info.activityInfo.name : label.toString(),
                    info.activityInfo.packageName,
                    info.activityInfo.name,
                    info.loadIcon(pm)));
        }
        Collections.sort(apps, Comparator.comparing(
                entry -> entry.label.toLowerCase(Locale.ROOT)));
    }

    private void renderApps(String filter) {
        if (grid == null) return;
        grid.removeAllViews();
        String needle = filter == null ? "" : filter.trim().toLowerCase(Locale.ROOT);
        int count = 0;
        for (AppEntry app : apps) {
            if (!app.label.toLowerCase(Locale.ROOT).contains(needle)) continue;
            grid.addView(createAppTile(app));
            count++;
        }
        if (count == 0) {
            TextView empty = text(getString(R.string.empty_apps), 14, MUTED, false);
            empty.setGravity(Gravity.CENTER);
            GridLayout.LayoutParams params = new GridLayout.LayoutParams();
            params.width = getResources().getDisplayMetrics().widthPixels - dp(40);
            params.height = dp(100);
            grid.addView(empty, params);
        }
    }

    private View createAppTile(AppEntry app) {
        LinearLayout tile = new LinearLayout(this);
        tile.setOrientation(LinearLayout.VERTICAL);
        tile.setGravity(Gravity.CENTER);
        tile.setPadding(dp(3), dp(10), dp(3), dp(10));
        tile.setContentDescription(app.label);
        tile.setOnClickListener(view -> launch(app));

        ImageView icon = new ImageView(this);
        icon.setImageDrawable(app.icon);
        icon.setScaleType(ImageView.ScaleType.FIT_CENTER);
        LinearLayout.LayoutParams iconParams =
                new LinearLayout.LayoutParams(dp(48), dp(48));
        tile.addView(icon, iconParams);

        TextView label = text(app.label, 11, INK, false);
        label.setGravity(Gravity.CENTER);
        label.setMaxLines(2);
        label.setEllipsize(android.text.TextUtils.TruncateAt.END);
        LinearLayout.LayoutParams labelParams =
                new LinearLayout.LayoutParams(-1, dp(34));
        labelParams.topMargin = dp(6);
        tile.addView(label, labelParams);

        GridLayout.LayoutParams params = new GridLayout.LayoutParams();
        params.width = (getResources().getDisplayMetrics().widthPixels - dp(40)) / 4;
        params.height = dp(102);
        tile.setLayoutParams(params);
        return tile;
    }

    private void launch(AppEntry app) {
        Intent intent = new Intent(Intent.ACTION_MAIN);
        intent.addCategory(Intent.CATEGORY_LAUNCHER);
        intent.setClassName(app.packageName, app.className);
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        try {
            startActivity(intent);
        } catch (ActivityNotFoundException | SecurityException error) {
            Toast.makeText(this, "Unable to open " + app.label, Toast.LENGTH_SHORT).show();
            loadApps();
            renderApps(search.getText().toString());
        }
    }
}

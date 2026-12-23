/*
 * SPDX-License-Identifier: Apache-2.0
 *
 * AETHER Home — initial functional launcher foundation.
 * App discovery is restricted to launcher activities; no QUERY_ALL_PACKAGES permission.
 */
package org.aether.launcher;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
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
import java.util.HashSet;
import java.util.Set;
import java.util.HashSet;
import java.util.Set;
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
    private LinearLayout dock;
    private EditText search;
    private TextView layoutButton;
    private LinearLayout dock;
    private final Set<String> pinnedPackages = new HashSet<>();
    private int gridColumns = 4;
    private int iconSizeDp = 48;
    private int tileHeightDp = 102;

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
        getWindow().setDecorFitsSystemWindows(false);
        getWindow().setStatusBarColor(Color.TRANSPARENT);
        getWindow().setNavigationBarColor(Color.TRANSPARENT);
        getWindow().setStatusBarContrastEnforced(false);
        getWindow().setNavigationBarContrastEnforced(false);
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
        renderDock();
        renderDock();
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
        root.setPadding(dp(20), dp(16), dp(20), dp(12));
        root.setBackgroundColor(BG);
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            Insets bars = insets.getInsets(
                    WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
            view.setPadding(dp(20), bars.top + dp(16), dp(20), bars.bottom + dp(12));
            return insets;
        });

        TextView eyebrow = text("A E T H E R", 11, ACCENT, true);
        eyebrow.setLetterSpacing(0.18f);
        root.addView(eyebrow);

        LinearLayout headingRow = new LinearLayout(this);
        headingRow.setGravity(Gravity.CENTER_VERTICAL);
        headingRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams headingParams =
                new LinearLayout.LayoutParams(-1, -2);
        headingParams.topMargin = dp(8);
        root.addView(headingRow, headingParams);

        TextView heading = text("Good day.", 30, INK, true);
        headingRow.addView(heading, new LinearLayout.LayoutParams(0, -2, 1f));

        TextClock clock = new TextClock(this);
        clock.setFormat24Hour("HH:mm");
        clock.setFormat12Hour("h:mm a");
        clock.setTextSize(18);
        clock.setTextColor(MUTED);
        clock.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        headingRow.addView(clock, new LinearLayout.LayoutParams(-2, -2));


        TextView subtitle = text("Your space, at a glance.", 14, MUTED, false);
        LinearLayout.LayoutParams subParams =
                new LinearLayout.LayoutParams(-1, -2);
        subParams.topMargin = dp(3);
        root.addView(subtitle, subParams);

        layoutButton = text("", 12, ACCENT, true);
        layoutButton.setPadding(0, dp(12), 0, dp(4));
        layoutButton.setOnClickListener(view -> showLayoutPicker());
        root.addView(layoutButton);

        search = new EditText(this);
        search.setSingleLine(true);
        search.setTextSize(15);
        search.setHint(getString(R.string.search_hint));
        search.setHintTextColor(MUTED);
        search.setTextColor(INK);
        search.setPadding(dp(16), 0, dp(16), 0);
        android.graphics.drawable.GradientDrawable searchBackground =
                new android.graphics.drawable.GradientDrawable();
        searchBackground.setColor(Color.WHITE);
        searchBackground.setCornerRadius(dp(18));
        searchBackground.setStroke(dp(1), Color.rgb(228, 230, 239));
        search.setBackground(searchBackground);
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

        dock = new LinearLayout(this);
        dock.setOrientation(LinearLayout.HORIZONTAL);
        dock.setGravity(Gravity.CENTER);
        dock.setPadding(dp(10), dp(8), dp(10), dp(8));
        android.graphics.drawable.GradientDrawable dockBackground =
                new android.graphics.drawable.GradientDrawable();
        dockBackground.setColor(Color.argb(235, 255, 255, 255));
        dockBackground.setCornerRadius(dp(24));
        dockBackground.setStroke(dp(1), Color.rgb(229, 231, 240));
        dock.setBackground(dockBackground);
        dock.setElevation(dp(4));
        LinearLayout.LayoutParams dockParams =
                new LinearLayout.LayoutParams(-1, dp(68));
        dockParams.topMargin = dp(10);
        dockParams.bottomMargin = dp(6);
        root.addView(dock, dockParams);

        grid = new GridLayout(this);
        applyLayoutPreset();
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

    private void applyLayoutPreset() {
        SharedPreferences preferences = getSharedPreferences("aether_home", MODE_PRIVATE);
        String preset = preferences.getString("home_layout", "simple");
        if ("balanced".equals(preset)) {
            gridColumns = 5;
            iconSizeDp = 44;
            tileHeightDp = 92;
            layoutButton.setText("AETHER Balanced  ·  5 columns  ▾");
        } else if ("dense".equals(preset)) {
            gridColumns = 5;
            iconSizeDp = 40;
            tileHeightDp = 84;
            layoutButton.setText("AETHER Dense  ·  5 columns  ▾");
        } else {
            gridColumns = 4;
            iconSizeDp = 48;
            tileHeightDp = 102;
            layoutButton.setText("AETHER Simple  ·  4 columns  ▾");
        }
        if (grid != null) grid.setColumnCount(gridColumns);
    }

    private void showLayoutPicker() {
        SharedPreferences preferences = getSharedPreferences("aether_home", MODE_PRIVATE);
        String current = preferences.getString("home_layout", "simple");
        int selected = "balanced".equals(current) ? 1 : ("dense".equals(current) ? 2 : 0);
        String[] options = {
                "AETHER Simple  ·  Spacious 4-column grid",
                "AETHER Balanced  ·  5-column grid",
                "AETHER Dense  ·  Compact 5-column grid"
        };
        String[] values = {"simple", "balanced", "dense"};
        new AlertDialog.Builder(this)
                .setTitle("Choose home layout")
                .setSingleChoiceItems(options, selected, (dialog, which) -> {
                    preferences.edit().putString("home_layout", values[which]).apply();
                    applyLayoutPreset();
                    renderApps(search == null ? "" : search.getText().toString());
                    dialog.dismiss();
                })
                .setNegativeButton("Cancel", null)
                .show();
    }

    private void loadApps() {
        apps.clear();
        SharedPreferences preferences = getSharedPreferences("aether_home", MODE_PRIVATE);
        pinnedPackages.clear();
        pinnedPackages.addAll(preferences.getStringSet("dock_packages", new HashSet<>()));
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
        renderDock();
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
        tile.setFocusable(true);
        tile.setOnClickListener(view -> launch(app));
        tile.setOnLongClickListener(view -> {
            showAppActions(app);
            return true;
        });
        tile.setOnLongClickListener(view -> {
            showPinOptions(app);
            return true;
        });

        ImageView icon = new ImageView(this);
        icon.setImageDrawable(app.icon);
        icon.setScaleType(ImageView.ScaleType.FIT_CENTER);
        LinearLayout.LayoutParams iconParams =
                new LinearLayout.LayoutParams(dp(iconSizeDp), dp(iconSizeDp));
        tile.addView(icon, iconParams);

        TextView label = text(app.label, gridColumns >= 5 ? 10.5f : 11f, INK, false);
        label.setGravity(Gravity.CENTER);
        label.setMaxLines(2);
        label.setEllipsize(android.text.TextUtils.TruncateAt.END);
        LinearLayout.LayoutParams labelParams =
                new LinearLayout.LayoutParams(-1, dp(34));
        labelParams.topMargin = dp(6);
        tile.addView(label, labelParams);

        GridLayout.LayoutParams params = new GridLayout.LayoutParams();
        params.width = (getResources().getDisplayMetrics().widthPixels - dp(40)) / gridColumns;
        params.height = dp(tileHeightDp);
        tile.setLayoutParams(params);
        return tile;
    }

    private void showPinOptions(AppEntry app) {
        Set<String> pinned = new HashSet<>(getSharedPreferences("aether_home", MODE_PRIVATE)
                .getStringSet("dock_apps", Collections.emptySet()));
        boolean isPinned = pinned.contains(app.packageName);
        String action = isPinned ? "Remove from dock" : "Add to dock";
        new AlertDialog.Builder(this)
                .setTitle(app.label)
                .setItems(new String[]{action}, (dialog, which) -> {
                    if (isPinned) {
                        pinned.remove(app.packageName);
                    } else if (pinned.size() < 4) {
                        pinned.add(app.packageName);
                    } else {
                        Toast.makeText(this, "The dock holds up to four apps", Toast.LENGTH_SHORT).show();
                        return;
                    }
                    getSharedPreferences("aether_home", MODE_PRIVATE).edit()
                            .putStringSet("dock_apps", pinned).apply();
                    renderDock();
                })
                .show();
    }

    private void renderDock() {
        if (dock == null) return;
        dock.removeAllViews();
        Set<String> pinned = getSharedPreferences("aether_home", MODE_PRIVATE)
                .getStringSet("dock_apps", Collections.emptySet());
        int count = 0;
        for (String packageName : pinned) {
            for (AppEntry app : apps) {
                if (!packageName.equals(app.packageName)) continue;
                ImageView icon = new ImageView(this);
                icon.setImageDrawable(app.icon);
                icon.setScaleType(ImageView.ScaleType.FIT_CENTER);
                icon.setContentDescription(app.label);
                icon.setOnClickListener(view -> launch(app));
                LinearLayout.LayoutParams params =
                        new LinearLayout.LayoutParams(0, dp(48), 1f);
                params.gravity = Gravity.CENTER;
                dock.addView(icon, params);
                count++;
                break;
            }
        }
        if (count == 0) {
            TextView hint = text("Long-press an app to add it to your dock", 12, MUTED, false);
            hint.setGravity(Gravity.CENTER);
            dock.addView(hint, new LinearLayout.LayoutParams(-1, -1));
        }
    }

    private void showAppActions(AppEntry app) {
        boolean pinned = pinnedPackages.contains(app.packageName);
        String action = pinned ? "Remove from dock" : "Add to dock";
        new AlertDialog.Builder(this)
                .setTitle(app.label)
                .setItems(new String[] {action}, (dialog, which) -> {
                    if (pinned) {
                        pinnedPackages.remove(app.packageName);
                    } else {
                        if (pinnedPackages.size() >= 4) {
                            Toast.makeText(this, "The dock holds up to four apps",
                                    Toast.LENGTH_SHORT).show();
                            return;
                        }
                        pinnedPackages.add(app.packageName);
                    }
                    getSharedPreferences("aether_home", MODE_PRIVATE).edit()
                            .putStringSet("dock_packages", new HashSet<>(pinnedPackages))
                            .apply();
                    renderDock();
                })
                .setNegativeButton("Cancel", null)
                .show();
    }

    private void renderDock() {
        if (dock == null) return;
        dock.removeAllViews();
        List<AppEntry> pinned = new ArrayList<>();
        for (AppEntry app : apps) {
            if (pinnedPackages.contains(app.packageName)
                    && pinned.stream().noneMatch(item -> item.packageName.equals(app.packageName))) {
                pinned.add(app);
            }
        }
        if (pinned.isEmpty()) {
            TextView hint = text("Hold an app to add it to your dock", 12, MUTED, false);
            hint.setGravity(Gravity.CENTER);
            dock.addView(hint, new LinearLayout.LayoutParams(-1, -1));
            return;
        }
        for (AppEntry app : pinned) {
            LinearLayout slot = new LinearLayout(this);
            slot.setOrientation(LinearLayout.VERTICAL);
            slot.setGravity(Gravity.CENTER);
            slot.setFocusable(true);
            slot.setContentDescription(app.label);
            slot.setOnClickListener(view -> launch(app));
            slot.setOnLongClickListener(view -> {
                showAppActions(app);
                return true;
            });
            ImageView icon = new ImageView(this);
            icon.setImageDrawable(app.icon);
            icon.setScaleType(ImageView.ScaleType.FIT_CENTER);
            icon.setContentDescription(app.label);
            slot.addView(icon, new LinearLayout.LayoutParams(dp(42), dp(42)));
            LinearLayout.LayoutParams slotParams =
                    new LinearLayout.LayoutParams(0, -1, 1f);
            dock.addView(slot, slotParams);
        }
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

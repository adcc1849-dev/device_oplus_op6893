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
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.provider.Settings;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.EditText;
import android.widget.GridLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.TextClock;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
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
    private LinearLayout categoryBar;
    private int selectedCategory = -2;
    private EditText search;
    private TextView layoutButton;
    private TextClock clock;
    private android.graphics.drawable.GradientDrawable layoutBackground;
    private android.graphics.drawable.GradientDrawable searchBackground;
    private android.graphics.drawable.GradientDrawable dockBackground;
    private int gridColumns = 4;
    private int iconSizeDp = 48;
    private int tileHeightDp = 102;
    private int lastContentWidth = 0;

    private static final class AppEntry {
        final String label;
        final String packageName;
        final String className;
        final Drawable icon;
        final int category;

        AppEntry(String label, String packageName, String className, Drawable icon,
                 int category) {
            this.label = label;
            this.packageName = packageName;
            this.className = className;
            this.icon = icon;
            this.category = category;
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
        WindowInsetsController bars = getWindow().getInsetsController();
        if (bars != null) {
            int appearance = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                    | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            bars.setSystemBarsAppearance(appearance, appearance);
        }
        buildShell();
    }

    @Override
    protected void onResume() {
        super.onResume();
        selectedCategory = getSharedPreferences("aether_home", MODE_PRIVATE)
                .getInt("selected_category", -2);
        applyLayoutPreset();
        applyHomePreferences();
        loadApps();
        renderApps(search == null ? "" : search.getText().toString());
    }

    private int dp(float value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }

    private int availableContentWidth() {
        if (root != null && root.getWidth() > 0) {
            return Math.max(dp(1), root.getWidth()
                    - root.getPaddingLeft() - root.getPaddingRight());
        }
        return Math.max(dp(1), getResources().getDisplayMetrics().widthPixels - dp(40));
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
            view.setPadding(Math.max(dp(20), bars.left + dp(12)),
                    bars.top + dp(16),
                    Math.max(dp(20), bars.right + dp(12)),
                    bars.bottom + dp(12));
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

        clock = new TextClock(this);
        clock.setFormat24Hour("HH:mm");
        clock.setFormat12Hour("h:mm a");
        clock.setTextSize(18);
        clock.setTextColor(MUTED);
        clock.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        headingRow.addView(clock, new LinearLayout.LayoutParams(-2, -2));

        ImageView settingsIcon = new ImageView(this);
        settingsIcon.setImageResource(R.drawable.ic_settings_24);
        settingsIcon.setContentDescription("AETHER Home settings");
        settingsIcon.setFocusable(true);
        settingsIcon.setPadding(dp(12), dp(12), dp(12), dp(12));
        settingsIcon.setMinimumWidth(dp(48));
        settingsIcon.setMinimumHeight(dp(48));
        settingsIcon.setOnClickListener(view ->
                startActivity(new Intent(this, SettingsActivity.class)));
        LinearLayout.LayoutParams settingsParams =
                new LinearLayout.LayoutParams(dp(48), dp(48));
        settingsParams.leftMargin = dp(8);
        headingRow.addView(settingsIcon, settingsParams);


        TextView subtitle = text("Your space, at a glance.", 14, MUTED, false);
        LinearLayout.LayoutParams subParams =
                new LinearLayout.LayoutParams(-1, -2);
        subParams.topMargin = dp(3);
        root.addView(subtitle, subParams);

        layoutButton = text("", 12, ACCENT, true);
        layoutButton.setPadding(dp(12), dp(8), dp(12), dp(8));
        layoutButton.setMinimumHeight(dp(48));
        layoutBackground = new android.graphics.drawable.GradientDrawable();
        layoutBackground.setColor(Color.argb(190, 255, 255, 255));
        layoutBackground.setCornerRadius(dp(16));
        layoutBackground.setStroke(dp(1), Color.rgb(229, 231, 240));
        layoutButton.setBackground(layoutBackground);
        layoutButton.setOnClickListener(view -> showLayoutPicker());
        root.addView(layoutButton);

        search = new EditText(this);
        search.setSingleLine(true);
        search.setImeOptions(EditorInfo.IME_ACTION_SEARCH);
        search.setContentDescription("Search installed apps");
        search.setTextSize(15);
        search.setHint(getString(R.string.search_hint));
        search.setHintTextColor(MUTED);
        search.setTextColor(INK);
        search.setPadding(dp(16), 0, dp(16), 0);
        searchBackground = new android.graphics.drawable.GradientDrawable();
        searchBackground.setColor(Color.argb(224, 255, 255, 255));
        searchBackground.setCornerRadius(dp(18));
        searchBackground.setStroke(dp(1), Color.rgb(228, 230, 239));
        search.setBackground(searchBackground);
        search.setElevation(dp(2));
        LinearLayout.LayoutParams searchParams =
                new LinearLayout.LayoutParams(-1, dp(50));
        searchParams.topMargin = dp(22);
        root.addView(search, searchParams);

        HorizontalScrollView categoryScroll = new HorizontalScrollView(this);
        categoryScroll.setHorizontalScrollBarEnabled(false);
        LinearLayout.LayoutParams categoryScrollParams =
                new LinearLayout.LayoutParams(-1, dp(52));
        categoryScrollParams.topMargin = dp(8);
        root.addView(categoryScroll, categoryScrollParams);
        categoryBar = new LinearLayout(this);
        categoryBar.setOrientation(LinearLayout.HORIZONTAL);
        categoryBar.setGravity(Gravity.CENTER_VERTICAL);
        categoryScroll.addView(categoryBar, new HorizontalScrollView.LayoutParams(-2, -1));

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
        dockBackground = new android.graphics.drawable.GradientDrawable();
        dockBackground.setColor(Color.argb(218, 255, 255, 255));
        dockBackground.setCornerRadius(dp(24));
        dockBackground.setStroke(dp(1), Color.argb(210, 255, 255, 255));
        dock.setBackground(dockBackground);
        dock.setElevation(dp(8));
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
        search.setOnEditorActionListener((view, actionId, event) -> {
            if (actionId == EditorInfo.IME_ACTION_SEARCH
                    || actionId == EditorInfo.IME_ACTION_DONE) {
                InputMethodManager input = (InputMethodManager)
                        getSystemService(INPUT_METHOD_SERVICE);
                if (input != null) {
                    input.hideSoftInputFromWindow(search.getWindowToken(), 0);
                }
                search.clearFocus();
                return true;
            }
            return false;
        });
        setContentView(root);
        root.addOnLayoutChangeListener((view, left, top, right, bottom,
                                        oldLeft, oldTop, oldRight, oldBottom) -> {
            int contentWidth = availableContentWidth();
            if (contentWidth != lastContentWidth) {
                lastContentWidth = contentWidth;
                if (!apps.isEmpty()) {
                    renderApps(search == null ? "" : search.getText().toString());
                }
            }
        });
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

    private void applyHomePreferences() {
        SharedPreferences preferences = getSharedPreferences("aether_home", MODE_PRIVATE);
        boolean showClock = preferences.getBoolean("show_clock", true);
        boolean showLabels = preferences.getBoolean("show_app_labels", true);
        boolean translucent = preferences.getBoolean("translucent_surfaces", true);
        if (clock != null) clock.setVisibility(showClock ? View.VISIBLE : View.GONE);
        int surfaceColor = translucent
                ? Color.argb(218, 255, 255, 255)
                : Color.WHITE;
        int searchColor = translucent
                ? Color.argb(224, 255, 255, 255)
                : Color.WHITE;
        if (layoutBackground != null) {
            layoutBackground.setColor(translucent
                    ? Color.argb(190, 255, 255, 255) : Color.WHITE);
        }
        if (searchBackground != null) searchBackground.setColor(searchColor);
        if (dockBackground != null) dockBackground.setColor(surfaceColor);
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
                    info.loadIcon(pm),
                    info.activityInfo.applicationInfo.category));
        }
        Collections.sort(apps, Comparator.comparing(
                entry -> entry.label.toLowerCase(Locale.ROOT)));
        List<String> savedOrder = getGridPackages();
        if (!savedOrder.isEmpty()) {
            java.util.Map<String, Integer> positions = new java.util.HashMap<>();
            for (int index = 0; index < savedOrder.size(); index++) {
                positions.put(savedOrder.get(index), index);
            }
            Collections.sort(apps, (left, right) -> {
                int leftPosition = positions.containsKey(left.packageName)
                        ? positions.get(left.packageName) : Integer.MAX_VALUE;
                int rightPosition = positions.containsKey(right.packageName)
                        ? positions.get(right.packageName) : Integer.MAX_VALUE;
                if (leftPosition != rightPosition) {
                    return Integer.compare(leftPosition, rightPosition);
                }
                return left.label.compareToIgnoreCase(right.label);
            });
        }
    }

    private void renderApps(String filter) {
        if (grid == null) return;
        grid.removeAllViews();
        String needle = filter == null ? "" : filter.trim().toLowerCase(Locale.ROOT);
        int count = 0;
        for (AppEntry app : apps) {
            if (!app.label.toLowerCase(Locale.ROOT).contains(needle)
                    && !app.packageName.toLowerCase(Locale.ROOT).contains(needle)) continue;
            if (selectedCategory != -2 && app.category != selectedCategory) continue;
            grid.addView(createAppTile(app));
            count++;
        }
        renderDock();
        renderCategories();
        if (count == 0) {
            TextView empty = text(getString(R.string.empty_apps), 14, MUTED, false);
            empty.setGravity(Gravity.CENTER);
            GridLayout.LayoutParams params = new GridLayout.LayoutParams();
            params.columnSpec = GridLayout.spec(0, gridColumns);
            params.width = availableContentWidth();
            params.height = dp(100);
            grid.addView(empty, params);
        }
    }

    private void renderCategories() {
        if (categoryBar == null) return;
        categoryBar.removeAllViews();
        addCategoryChip("All", -2);
        int[] known = {
                ApplicationInfo.CATEGORY_SOCIAL,
                ApplicationInfo.CATEGORY_PRODUCTIVITY,
                ApplicationInfo.CATEGORY_AUDIO,
                ApplicationInfo.CATEGORY_VIDEO,
                ApplicationInfo.CATEGORY_IMAGE,
                ApplicationInfo.CATEGORY_GAME,
                ApplicationInfo.CATEGORY_MAPS,
                ApplicationInfo.CATEGORY_NEWS,
                ApplicationInfo.CATEGORY_UNDEFINED
        };
        Set<Integer> present = new HashSet<>();
        for (AppEntry app : apps) present.add(app.category);
        for (int category : known) {
            if (present.contains(category)) addCategoryChip(categoryName(category), category);
        }
    }

    private String categoryName(int category) {
        switch (category) {
            case ApplicationInfo.CATEGORY_SOCIAL: return "Social";
            case ApplicationInfo.CATEGORY_PRODUCTIVITY: return "Productivity";
            case ApplicationInfo.CATEGORY_AUDIO: return "Audio";
            case ApplicationInfo.CATEGORY_VIDEO: return "Video";
            case ApplicationInfo.CATEGORY_IMAGE: return "Photos";
            case ApplicationInfo.CATEGORY_GAME: return "Games";
            case ApplicationInfo.CATEGORY_MAPS: return "Maps";
            case ApplicationInfo.CATEGORY_NEWS: return "News";
            default: return "Other";
        }
    }

    private void addCategoryChip(String label, int category) {
        boolean selected = selectedCategory == category;
        TextView chip = text(label, 12, selected ? Color.WHITE : MUTED, true);
        chip.setSelected(selected);
        chip.setContentDescription(label + " app filter" + (selected ? ", selected" : ""));
        chip.setGravity(Gravity.CENTER);
        chip.setPadding(dp(14), dp(7), dp(14), dp(7));
        chip.setFocusable(true);
        android.graphics.drawable.GradientDrawable background =
                new android.graphics.drawable.GradientDrawable();
        background.setColor(selected ? ACCENT : Color.argb(205, 255, 255, 255));
        background.setCornerRadius(dp(18));
        if (!selected) background.setStroke(dp(1), Color.rgb(229, 231, 240));
        chip.setBackground(background);
        LinearLayout.LayoutParams params =
                new LinearLayout.LayoutParams(-2, dp(48));
        params.rightMargin = dp(7);
        categoryBar.addView(chip, params);
        chip.setOnClickListener(view -> {
            selectedCategory = category;
            getSharedPreferences("aether_home", MODE_PRIVATE).edit()
                    .putInt("selected_category", category).apply();
            renderApps(search == null ? "" : search.getText().toString());
        });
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
        label.setVisibility(getSharedPreferences("aether_home", MODE_PRIVATE)
                .getBoolean("show_app_labels", true) ? View.VISIBLE : View.GONE);
        label.setMaxLines(2);
        label.setEllipsize(android.text.TextUtils.TruncateAt.END);
        LinearLayout.LayoutParams labelParams =
                new LinearLayout.LayoutParams(-1, dp(34));
        labelParams.topMargin = dp(6);
        tile.addView(label, labelParams);

        GridLayout.LayoutParams params = new GridLayout.LayoutParams();
        params.width = availableContentWidth() / gridColumns;
        params.height = dp(tileHeightDp);
        tile.setLayoutParams(params);
        return tile;
    }

    private List<String> getDockPackages() {
        SharedPreferences preferences = getSharedPreferences("aether_home", MODE_PRIVATE);
        String storedOrder = preferences.getString("dock_apps_order", "");
        List<String> ordered = new ArrayList<>();
        if (!storedOrder.isEmpty()) {
            for (String packageName : storedOrder.split("\\|")) {
                if (!packageName.isEmpty() && !ordered.contains(packageName)) {
                    ordered.add(packageName);
                }
            }
        } else {
            ordered.addAll(preferences.getStringSet("dock_apps", Collections.emptySet()));
            Collections.sort(ordered);
        }
        return ordered;
    }

    private List<String> getGridPackages() {
        String stored = getSharedPreferences("aether_home", MODE_PRIVATE)
                .getString("app_grid_order", "");
        List<String> ordered = new ArrayList<>();
        if (!stored.isEmpty()) {
            for (String packageName : stored.split("\\|")) {
                if (!packageName.isEmpty() && !ordered.contains(packageName)) {
                    ordered.add(packageName);
                }
            }
        }
        return ordered;
    }

    private void moveAppInGrid(AppEntry app, int direction) {
        List<String> order = new ArrayList<>();
        for (AppEntry entry : apps) order.add(entry.packageName);
        int index = order.indexOf(app.packageName);
        int target = index + direction;
        if (index < 0 || target < 0 || target >= order.size()) {
            Toast.makeText(this, "App is already at the edge of the grid",
                    Toast.LENGTH_SHORT).show();
            return;
        }
        Collections.swap(order, index, target);
        getSharedPreferences("aether_home", MODE_PRIVATE).edit()
                .putString("app_grid_order", String.join("|", order)).apply();
        loadApps();
        renderApps(search == null ? "" : search.getText().toString());
    }

    private void saveDockPackages(List<String> packages) {
        getSharedPreferences("aether_home", MODE_PRIVATE).edit()
                .putString("dock_apps_order", String.join("|", packages))
                .putStringSet("dock_apps", new HashSet<>(packages))
                .apply();
    }

    private void showPinOptions(AppEntry app) {
        List<String> pinned = getDockPackages();
        int currentIndex = pinned.indexOf(app.packageName);
        boolean isPinned = currentIndex >= 0;
        String[] options = isPinned
                ? new String[]{"Remove from dock", "Move left in dock", "Move right in dock",
                        "Move earlier in apps", "Move later in apps", "App info"}
                : new String[]{"Add to dock", "Move earlier in apps", "Move later in apps", "App info"};
        new AlertDialog.Builder(this)
                .setTitle(app.label)
                .setItems(options, (dialog, which) -> {
                    int infoIndex = isPinned ? 5 : 3;
                    int moveEarlierIndex = isPinned ? 3 : 1;
                    int moveLaterIndex = isPinned ? 4 : 2;
                    if (which == infoIndex) {
                        openAppInfo(app);
                        return;
                    }
                    if (which == moveEarlierIndex) {
                        moveAppInGrid(app, -1);
                        return;
                    }
                    if (which == moveLaterIndex) {
                        moveAppInGrid(app, 1);
                        return;
                    }
                    if (!isPinned) {
                        if (pinned.size() >= 4) {
                            Toast.makeText(this, "The dock holds up to four apps", Toast.LENGTH_SHORT).show();
                            return;
                        }
                        pinned.add(app.packageName);
                    } else if (which == 0) {
                        pinned.remove(app.packageName);
                    } else if (which == 1 && currentIndex > 0) {
                        Collections.swap(pinned, currentIndex, currentIndex - 1);
                    } else if (which == 2 && currentIndex < pinned.size() - 1) {
                        Collections.swap(pinned, currentIndex, currentIndex + 1);
                    } else {
                        return;
                    }
                    saveDockPackages(pinned);
                    renderDock();
                })
                .setNegativeButton("Cancel", null)
                .show();
    }

    private void openAppInfo(AppEntry app) {
        Intent intent = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS);
        intent.setData(Uri.fromParts("package", app.packageName, null));
        try {
            startActivity(intent);
        } catch (ActivityNotFoundException | SecurityException error) {
            Toast.makeText(this, "App information is unavailable", Toast.LENGTH_SHORT).show();
        }
    }

    private void renderDock() {
        if (dock == null) return;
        dock.removeAllViews();
        List<String> pinned = getDockPackages();
        Set<String> available = new HashSet<>();
        for (AppEntry app : apps) available.add(app.packageName);
        boolean pruned = pinned.removeIf(packageName -> !available.contains(packageName));
        if (pruned) saveDockPackages(pinned);
        int count = 0;
        for (String packageName : pinned) {
            for (AppEntry app : apps) {
                if (!packageName.equals(app.packageName)) continue;
                ImageView icon = new ImageView(this);
                icon.setImageDrawable(app.icon);
                icon.setScaleType(ImageView.ScaleType.FIT_CENTER);
                icon.setContentDescription(app.label);
                icon.setFocusable(true);
                icon.setOnClickListener(view -> launch(app));
                icon.setOnLongClickListener(view -> {
                    showPinOptions(app);
                    return true;
                });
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

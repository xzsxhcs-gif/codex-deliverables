using System.ComponentModel;
using System.Diagnostics;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using Microsoft.Win32;
using Forms = System.Windows.Forms;

namespace OopsGuard.Desktop;

public partial class MainWindow : Window
{
    private readonly string folder;
    private readonly JsonFile<Settings> settingsFile;
    private Settings settings;
    private readonly EventLog log;
    private readonly GuardHost host;
    private readonly AudioModule audio;
    private readonly TrafficModule traffic;
    private readonly IGuardModule[] modules;
    private readonly Forms.NotifyIcon tray;
    private bool ready, closing;
    private const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
    private sealed record Choice(string Id, string Caption);

    public MainWindow(string? dataFolder = null)
    {
        InitializeComponent();
        folder = dataFolder ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "OopsGuard");
        settingsFile = new(Path.Combine(folder, "settings.json"), () => new());
        string? configIssue = null;
        try { settings = settingsFile.Read(); }
        catch (System.Text.Json.JsonException error)
        {
            var bad = Path.Combine(folder, $"settings-damaged-{Guid.NewGuid():N}.json");
            File.Move(Path.Combine(folder, "settings.json"), bad);
            settings = new();
            configIssue = "配置损坏，已保留原件并关闭守卫。可在音频页确认恢复。" + error.Message;
        }
        log = new(folder);
        host = new(log.Record);
        host.Dispatch("系统", log.Load);
        if (configIssue != null) host.Event("系统", Health.Warning, configIssue);
        audio = new(Dispatcher, () => settings, host, folder);
        traffic = new(Dispatcher, () => settings, host, folder);
        modules = [audio, traffic];
        tray = new Forms.NotifyIcon { Text = "OopsGuard · 防护中心", Icon = System.Drawing.SystemIcons.Shield, Visible = true };
        var menu = new Forms.ContextMenuStrip();
        menu.Items.Add("打开防护中心", null, (_, _) => Reveal());
        menu.Items.Add("退出（保留端点静音）", null, (_, _) => ExitApp());
        tray.ContextMenuStrip = menu;
        tray.DoubleClick += (_, _) => Reveal();
        log.Notify = e =>
        {
            if (settings.Notifications)
                tray.ShowBalloonTip(5000, e.Module, e.Text, Forms.ToolTipIcon.Warning);
        };
        History.ItemsSource = log.Entries;
        log.Entries.CollectionChanged += (_, _) => RenderRecent();
        host.Updated += RenderStatus;
        DataPath.Text = folder;
        RouteOnReturn.IsChecked = settings.RestoreHeadsetRoute;
        Ssid.Text = settings.Hotspot;
        SessionLimit.Text = settings.Limits.SessionMiB.ToString();
        DayLimit.Text = settings.Limits.DayMiB.ToString();
        MonthLimit.Text = settings.Limits.MonthMiB.ToString();
        RateLimit.Text = settings.Limits.RateMiBps.ToString();
        ThemePicker.SelectedIndex = settings.Theme switch { "Light" => 1, "Dark" => 2, _ => 0 };
        ApplyTheme();
        Notify.IsChecked = settings.Notifications;
        host.Dispatch("系统", () =>
        {
            using var key = Registry.CurrentUser.OpenSubKey(RunKey);
            Startup.IsChecked = key?.GetValue("OopsGuard") != null;
        });
        ready = true;
        Nav.SelectedIndex = 0;
        SystemEvents.PowerModeChanged += PowerChanged;
        foreach (var module in modules) host.Dispatch(module.Name, module.Configure);
        RenderRecent();
    }

    internal void Smoke()
    {
        for (int page = 0; page < Nav.Items.Count; page++)
        {
            Nav.SelectedIndex = page;
            UpdateLayout();
            if (!Pages.Children[page].IsVisible) throw new InvalidOperationException("Navigation failed");
        }
        foreach (int theme in new[] { 2, 1, 0 }) ThemePicker.SelectedIndex = theme;
        if (settings.AudioEnabled || settings.TrafficEnabled || audio.Pending != 0)
            throw new InvalidOperationException("First-run modules must be inactive");
        closing = true;
        Close();
    }

    private void Save(Settings next) { settingsFile.Write(next); settings = next; }
    private void Reveal() { Show(); if (WindowState == WindowState.Minimized) WindowState = WindowState.Normal; Activate(); }
    private void ExitApp() { closing = true; Close(); Application.Current.Shutdown(); }
    protected override void OnClosing(CancelEventArgs e)
    {
        if (!closing && !Dispatcher.HasShutdownStarted) { e.Cancel = true; Hide(); }
        base.OnClosing(e);
    }
    protected override void OnClosed(EventArgs e)
    {
        SystemEvents.PowerModeChanged -= PowerChanged;
        foreach (var module in modules) host.Dispatch(module.Name, module.Dispose);
        tray.Visible = false;
        tray.ContextMenuStrip?.Dispose();
        tray.Dispose();
        base.OnClosed(e);
    }

    private void PowerChanged(object sender, PowerModeChangedEventArgs e)
    {
        if (e.Mode is not (PowerModes.Resume or PowerModes.Suspend) || Dispatcher.HasShutdownStarted) return;
        Dispatcher.BeginInvoke(() =>
        {
            if (closing) return;
            host.Dispatch(TrafficPolicy.Name, () => traffic.PowerChanged(e.Mode == PowerModes.Suspend));
            if (e.Mode == PowerModes.Resume) host.Dispatch(AudioPolicy.Name, audio.Configure);
        });
    }

    private void Navigate(object sender, SelectionChangedEventArgs e)
    {
        if (!ready) return;
        for (int i = 0; i < Pages.Children.Count; i++)
            Pages.Children[i].Visibility = i == Nav.SelectedIndex ? Visibility.Visible : Visibility.Collapsed;
        if (Nav.SelectedIndex == 1) host.Dispatch(AudioPolicy.Name, LoadDevices);
        if (Nav.SelectedIndex == 2) RenderUsage();
        if (Nav.SelectedIndex == 3) StorageNote.Text = log.StorageError is { } detail
            ? "日志存储异常：" + detail : log.Entries.Count == 0 ? "暂无防护事件" : "最近 300 条本机事件";
    }
    private void OpenAudio(object sender, RoutedEventArgs e) => Nav.SelectedIndex = 1;
    private void OpenTraffic(object sender, RoutedEventArgs e) => Nav.SelectedIndex = 2;
    private void RenderRecent()
    {
        Recent.Text = log.Entries.FirstOrDefault() is { } e ? $"{e.Time:MM-dd HH:mm:ss}  {e.Module} · {e.Text}" : "暂无防护事件";
    }
    private void RenderStatus(string module)
    {
        if (!host.States.TryGetValue(module, out var status)) return;
        var label = status.Health switch { Health.Off => "关闭", Health.Ok => "正常", Health.Warning => "警告", _ => "异常" };
        var value = $"{label}  ·  {status.Detail}";
        if (module == AudioPolicy.Name)
        {
            AudioSummary.Text = AudioState.Text = value;
            try { Recovery.Text = $"待恢复端点：{audio.Pending} 个。恢复操作仅还原原静音开关。"; }
            catch (Exception error) { Recovery.Text = "恢复记录无法读取：" + error.Message; }
        }
        if (module == TrafficPolicy.Name) { TrafficSummary.Text = TrafficState.Text = value; RenderUsage(); }
    }
    private void RenderUsage()
    {
        try
        {
            var data = traffic.Meter.Read(settings.Hotspot);
            if (data?.SessionStart == null)
            {
                HomeUsage.Text = UsageText.Text = "暂无已采集用量";
                Alerts.Text = "";
                return;
            }
            var day = DateTime.Now;
            var speed = traffic.Meter.BytesPerSecond is double rate ? $"{rate / TrafficPolicy.MiB:N2} MiB/s" : "—";
            HomeUsage.Text = $"今日 {Format(data.Day(day))}  ·  本月 {Format(data.Month(day))}";
            UsageText.Text = $"{(traffic.Meter.Connected ? "本次" : "上次")}连接 {Format(data.SessionBytes)}  ·  {data.SessionStart:MM-dd HH:mm} 起\n{HomeUsage.Text}  ·  当前速率 {speed}";
            var pending = data.Notices.Where(n => !n.Confirmed).ToList();
            Alerts.Text = pending.Count == 0 ? "暂无待确认提醒" : $"{pending.Count} 条待确认\n" +
                string.Join("\n", pending.TakeLast(5).Select(n => $"{n.At:MM-dd HH:mm}  {n.Message}"));
        }
        catch (Exception error) { HomeUsage.Text = UsageText.Text = "统计无法读取：" + error.Message; }
    }
    private static string Format(long bytes) => $"{bytes / (double)TrafficPolicy.MiB:N2} MiB";

    private void LoadDevices()
    {
        var snapshot = audio.Discover();
        var duplicates = snapshot.Outputs.GroupBy(d => d.Name).Where(g => g.Count() > 1)
            .Select(g => g.Key).ToHashSet();
        var choices = snapshot.Outputs.Select(d => new Choice(d.Id,
            $"{d.Name}{(duplicates.Contains(d.Name) ? " [" + d.Id[^Math.Min(9,d.Id.Length)..] + "]" : "")} · {d.Transport}{(d.Active ? "" : " · 离线")}{(d.Id == snapshot.DefaultId ? " · 默认" : "")}")).ToList();
        foreach (var id in settings.Speakers.Append(settings.Headset).Where(id => id.Length > 0).Distinct())
            if (choices.All(x => x.Id != id)) choices.Add(new(id, "已保存的离线端点 · " + id));
        Headset.ItemsSource = choices;
        Headset.SelectedValue = settings.Headset;
        Speakers.ItemsSource = choices;
        foreach (var choice in choices.Where(d => settings.Speakers.Contains(d.Id))) Speakers.SelectedItems.Add(choice);
    }
    private void RefreshDevices(object sender, RoutedEventArgs e) => host.Dispatch(AudioPolicy.Name, LoadDevices);
    private void SoundSettings(object sender, RoutedEventArgs e) => host.Dispatch(AudioPolicy.Name, () =>
        Process.Start(new ProcessStartInfo("ms-settings:sound") { UseShellExecute = true }));

    private void EnableAudio(object sender, RoutedEventArgs e) => host.Dispatch(AudioPolicy.Name, () =>
    {
        var ids = Speakers.SelectedItems.Cast<Choice>().Select(x => x.Id).Distinct().ToArray();
        if (Headset.SelectedValue is not string id || ids.Length == 0 || ids.Contains(id))
        { MessageBox.Show(this, "请选择目标耳机和至少一个不同的扬声器。"); return; }
        if (audio.RecoveryEntries.Keys.Except(ids).Any())
        { MessageBox.Show(this, "更换受保护扬声器前，请先解除保护并恢复原端点。"); return; }
        bool begin = !settings.AudioEnabled || settings.Headset != id || settings.HeadsetActivation == Guid.Empty;
        Save(settings with { AudioEnabled = true, Headset = id, Speakers = ids,
            HeadsetActivation = begin ? Guid.NewGuid() : settings.HeadsetActivation,
            RestoreHeadsetRoute = RouteOnReturn.IsChecked == true });
        audio.Configure(begin);
    });
    private void DisableAudio(object sender, RoutedEventArgs e) => host.Dispatch(AudioPolicy.Name, () =>
    {
        Save(settings with { AudioEnabled = false });
        audio.Configure();
    });
    private void RestoreAudio(object sender, RoutedEventArgs e)
    {
        bool yes = MessageBox.Show(this, "将关闭音频守卫，并恢复已登记端点的原静音状态。正在播放的声音可能立即外放。继续吗？",
            "确认解除扬声器保护", MessageBoxButton.YesNo, MessageBoxImage.Warning, MessageBoxResult.No) == MessageBoxResult.Yes;
        if (!yes) return;
        host.Dispatch(AudioPolicy.Name, () =>
        {
            Save(settings with { AudioEnabled = false });
            audio.Configure();
            audio.Restore(true);
        });
    }

    private void EnableTraffic(object sender, RoutedEventArgs e) => host.Dispatch(TrafficPolicy.Name, () =>
    {
        var name = Ssid.Text;
        if (string.IsNullOrWhiteSpace(name) || System.Text.Encoding.UTF8.GetByteCount(name) > 32 ||
            !long.TryParse(SessionLimit.Text, out long session) || !long.TryParse(DayLimit.Text, out long day) ||
            !long.TryParse(MonthLimit.Text, out long month) || !long.TryParse(RateLimit.Text, out long rate) ||
            !new Limits(session, day, month, rate).Valid)
        { MessageBox.Show(this, "请输入 1–32 字节的热点名称和 1–100000000 范围内的整数阈值。"); return; }
        bool same = settings.TrafficEnabled && settings.Hotspot == name && traffic.Meter.Connected;
        Save(settings with { TrafficEnabled = true, Hotspot = name, Limits = new(session, day, month, rate) });
        if (!same) { ApplicationRows.Text = ""; traffic.Configure(); }
    });
    private void DisableTraffic(object sender, RoutedEventArgs e) => host.Dispatch(TrafficPolicy.Name, () =>
    {
        Save(settings with { TrafficEnabled = false });
        ApplicationRows.Text = "";
        traffic.Configure();
    });
    private void ConfirmAlerts(object sender, RoutedEventArgs e) => host.Dispatch(TrafficPolicy.Name, () =>
    { traffic.Confirm(); RenderUsage(); });
    private async void AppUsage(object sender, RoutedEventArgs e)
    {
        var button = (Button)sender;
        button.IsEnabled = false;
        ApplicationRows.Text = "正在查询 Windows 应用用量…";
        try { ApplicationRows.Text = await traffic.Applications(); }
        catch (Exception error) { ApplicationRows.Text = "应用明细不可用，网卡总量仍独立记录。\n" + error.Message; }
        finally { button.IsEnabled = true; }
    }

#pragma warning disable WPF0001
    private void ApplyTheme() => Application.Current.ThemeMode = settings.Theme switch
    {
        "Light" => ThemeMode.Light, "Dark" => ThemeMode.Dark, _ => ThemeMode.System
    };
#pragma warning restore WPF0001
    private void ThemeChanged(object sender, SelectionChangedEventArgs e)
    {
        if (!ready) return;
        host.Dispatch("系统", () =>
        { Save(settings with { Theme = ThemePicker.SelectedIndex switch { 1 => "Light", 2 => "Dark", _ => "System" } }); ApplyTheme(); });
    }
    private void SetNotifications(object sender, RoutedEventArgs e) =>
        host.Dispatch("系统", () => Save(settings with { Notifications = Notify.IsChecked == true }));
    private void SetStartup(object sender, RoutedEventArgs e) => host.Dispatch("系统", () =>
    {
        using var key = Registry.CurrentUser.CreateSubKey(RunKey);
        try
        {
            var exe = Environment.ProcessPath ?? throw new IOException("启动程序路径不可用");
            if (Startup.IsChecked == true)
            {
                if (!Path.GetFileName(exe).Equals("OopsGuard.exe", StringComparison.OrdinalIgnoreCase))
                    throw new IOException("请从发布目录的 OopsGuard.exe 设置自启动。");
                key.SetValue("OopsGuard", "\"" + exe + "\" --tray");
            }
            else key.DeleteValue("OopsGuard", false);
        }
        finally { Startup.IsChecked = key.GetValue("OopsGuard") != null; }
    });
}

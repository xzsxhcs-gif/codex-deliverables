using System.Globalization;

namespace OopsGuard.Core;

public sealed record MeterSample(DateTimeOffset At, long Received, long Sent);
public sealed record TrafficNotice(DateTimeOffset At, string Message, bool Confirmed = false);
public sealed record Usage
{
    public Dictionary<string, long> Days { get; init; } = [];
    public long SessionBytes { get; set; }
    public DateTimeOffset? SessionStart { get; set; }
    public string? WarnedDay { get; set; }
    public string? WarnedMonth { get; set; }
    public bool WarnedSession { get; set; }
    public List<TrafficNotice> Notices { get; init; } = [];
    public long Day(DateTime local) => Days.GetValueOrDefault(Key(local));
    public long Month(DateTime local)
    {
        var prefix = local.ToString("yyyy-MM", CultureInfo.InvariantCulture);
        return Days.Where(pair => pair.Key.StartsWith(prefix, StringComparison.Ordinal)).Sum(pair => pair.Value);
    }
    internal static string Key(DateTime day) => day.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
}

public sealed class TrafficPolicy(JsonFile<Dictionary<string, Usage>> file, TimeZoneInfo zone)
{
    public const string Name = "TrafficGuard";
    public const long MiB = 1024 * 1024;
    private MeterSample? previous;
    private string? ssid, adapter;
    private int fastSamples;
    private bool rateWarned;
    public bool Connected => ssid != null;
    public double? BytesPerSecond { get; private set; }
    public Usage? Read(string hotspot) => file.Read().GetValueOrDefault(hotspot);

    public void Close()
    {
        ssid = adapter = null;
        Invalidate();
    }

    public void Invalidate()
    {
        previous = null;
        BytesPerSecond = null;
        fastSamples = 0;
        rateWarned = false;
    }

    public IReadOnlyList<string> Sample(string hotspot, string adapterId, MeterSample current, Limits limits)
    {
        if (!limits.Valid || current.Received < 0 || current.Sent < 0)
            throw new ArgumentOutOfRangeException(nameof(current));
        var book = file.Read();
        if (!book.TryGetValue(hotspot, out var usage)) book[hotspot] = usage = new();
        if (ssid != hotspot || adapter != adapterId)
        {
            usage.SessionStart = current.At;
            usage.SessionBytes = 0;
            usage.WarnedSession = false;
            file.Write(book);
            Invalidate();
            ssid = hotspot;
            adapter = adapterId;
        }
        var last = previous;
        var interval = last == null ? TimeSpan.Zero : current.At - last.At;
        if (last == null || interval <= TimeSpan.Zero || interval > TimeSpan.FromSeconds(60) ||
            last.Received > current.Received || last.Sent > current.Sent)
        {
            Invalidate();
            previous = current;
            return [];
        }
        long bytes = checked(current.Received - last.Received + (current.Sent - last.Sent));
        var rate = bytes / interval.TotalSeconds;
        var local = TimeZoneInfo.ConvertTime(current.At, zone).DateTime;
        var day = Usage.Key(local);
        var month = day[..7];
        var alerts = new List<string>();
        if (bytes > 0)
        {
            usage.SessionBytes = checked(usage.SessionBytes + bytes);
            var fromLocal = TimeZoneInfo.ConvertTime(last.At, zone).DateTime;
            long earlier = 0;
            if (fromLocal.Date < local.Date)
            {
                // Allocate the single straddling interval proportionally.
                var midnight = new DateTimeOffset(local.Date, zone.GetUtcOffset(local.Date));
                earlier = (long)(bytes * Math.Clamp((midnight - last.At) / interval, 0, 1));
                AddDay(usage, Usage.Key(fromLocal), earlier);
            }
            AddDay(usage, day, bytes - earlier);
            foreach (var old in usage.Days.Keys.Where(k =>
                string.CompareOrdinal(k, Usage.Key(local.AddDays(-62))) < 0).ToArray()) usage.Days.Remove(old);
        }

        if (!usage.WarnedSession && usage.SessionBytes >= limits.SessionMiB * MiB)
        { usage.WarnedSession = true; alerts.Add("本次连接流量已达提醒阈值"); }
        if (usage.WarnedDay != day && usage.Day(local) >= limits.DayMiB * MiB)
        { usage.WarnedDay = day; alerts.Add("今日热点流量已达提醒阈值"); }
        if (usage.WarnedMonth != month && usage.Month(local) >= limits.MonthMiB * MiB)
        { usage.WarnedMonth = month; alerts.Add("本月热点流量已达提醒阈值"); }

        bool fast = rate >= limits.RateMiBps * MiB;
        var nextFast = fast ? Math.Min(2, fastSamples + 1) : 0;
        bool nextWarned = fast && rateWarned;
        if (nextFast == 2 && !nextWarned)
        { alerts.Add("连续两个采样区间达到大流量速率阈值"); nextWarned = true; }
        foreach (var message in alerts) usage.Notices.Add(new(current.At, message));
        if (usage.Notices.Count > 200) usage.Notices.RemoveRange(0, usage.Notices.Count - 200);
        if (bytes > 0 || alerts.Count > 0) file.Write(book);
        // Advance the baseline only after a successful durable update.
        previous = current;
        fastSamples = nextFast;
        rateWarned = nextWarned;
        BytesPerSecond = rate;
        return alerts;
    }

    private static void AddDay(Usage usage, string key, long bytes) =>
        usage.Days[key] = checked(usage.Days.GetValueOrDefault(key) + bytes);

    public void Confirm(string hotspot)
    {
        var book = file.Read();
        if (!book.TryGetValue(hotspot, out var usage)) return;
        for (int i = 0; i < usage.Notices.Count; i++)
            usage.Notices[i] = usage.Notices[i] with { Confirmed = true };
        file.Write(book);
    }
}

using System.Text.Json;
using System.Collections.ObjectModel;

namespace OopsGuard.Desktop;

internal sealed class EventLog(string folder)
{
    private string PathName => Path.Combine(folder, "events.jsonl");
    public ObservableCollection<GuardEvent> Entries { get; } = [];
    public Action<GuardEvent>? Notify { get; set; }
    public string? StorageError { get; private set; }
    public void Load()
    {
        foreach (var path in new[] { PathName + ".1", PathName })
        {
            if (!File.Exists(path)) continue;
            foreach (var line in File.ReadLines(path).TakeLast(300))
            {
                try { if (JsonSerializer.Deserialize<GuardEvent>(line) is { } e) Add(e); }
                catch (JsonException) { StorageError = "记录文件含无法读取的行"; }
            }
        }
    }
    private void Add(GuardEvent e)
    {
        Entries.Insert(0, e);
        if (Entries.Count > 300) Entries.RemoveAt(Entries.Count - 1);
    }
    public void Record(GuardEvent e)
    {
        // Limit repeated driver/storage failures to one log entry per minute.
        if (Entries.FirstOrDefault() is { } last && last.Module == e.Module && last.Text == e.Text &&
            last.Level == e.Level && e.Time - last.Time < TimeSpan.FromMinutes(1)) return;
        Add(e);
        try
        {
            Directory.CreateDirectory(folder);
            if (File.Exists(PathName) && new FileInfo(PathName).Length >= 1024 * 1024)
                File.Move(PathName, PathName + ".1", true);
            File.AppendAllText(PathName, JsonSerializer.Serialize(e) + Environment.NewLine);
        }
        catch (Exception error) { StorageError = error.Message; }
        if (e.Level is Health.Warning or Health.Error)
        {
            try { Notify?.Invoke(e); } catch (Exception) { /* The event is still visible in the journal. */ }
        }
    }
}

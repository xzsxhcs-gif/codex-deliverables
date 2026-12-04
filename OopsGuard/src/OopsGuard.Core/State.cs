using System.Text.Json;

namespace OopsGuard.Core;

public sealed record Settings
{
    public bool AudioEnabled { get; init; }
    public bool RestoreHeadsetRoute { get; init; }
    public Guid HeadsetActivation { get; init; }
    public string Headset { get; init; } = "";
    public string[] Speakers { get; init; } = [];
    public bool TrafficEnabled { get; init; }
    public string Hotspot { get; init; } = "";
    public Limits Limits { get; init; } = new();
    public string Theme { get; init; } = "System";
    public bool Notifications { get; init; } = true;
}

public sealed record Limits(long SessionMiB = 500, long DayMiB = 1024,
    long MonthMiB = 10240, long RateMiBps = 5)
{
    public bool Valid => new[] { SessionMiB, DayMiB, MonthMiB, RateMiBps }
        .All(value => value is > 0 and <= 100_000_000);
}

// A missing file is a fresh installation. An unreadable existing file must never
// silently become an empty recovery journal.
public sealed class JsonFile<T>(string path, Func<T> initial) where T : class
{
    private static readonly JsonSerializerOptions Options = new() { WriteIndented = true };
    public T Read() => File.Exists(path)
        ? JsonSerializer.Deserialize<T>(File.ReadAllBytes(path), Options)
            ?? throw new InvalidDataException($"记录为空：{Path.GetFileName(path)}")
        : initial();

    public void Write(T value)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path))!);
        var temp = path + ".tmp";
        using (var file = new FileStream(temp, FileMode.Create, FileAccess.Write, FileShare.None))
        {
            JsonSerializer.Serialize(file, value, Options);
            file.Flush(flushToDisk: true);
        }
        File.Move(temp, path, overwrite: true);
    }
}

public enum Health { Off, Ok, Warning, Error }
public sealed record ModuleStatus(Health Health, string Detail);
public sealed record GuardEvent(DateTimeOffset Time, string Module, Health Level, string Text);

// Every entry point (native callback, timer, user command) is dispatched by
// its owner on one serialized context. One handler failure stays local.
public sealed class GuardHost(Action<GuardEvent> publish)
{
    public Dictionary<string, ModuleStatus> States { get; } = [];
    public event Action<string>? Updated;
    public void Status(string module, Health health, string detail)
    {
        States[module] = new(health, detail);
        Updated?.Invoke(module);
    }

    public void Event(string module, Health level, string text) =>
        publish(new(DateTimeOffset.Now, module, level, text));

    public void Failure(string module, Exception error)
    {
        var message = $"{error.GetType().Name} · {error.Message}";
        Status(module, Health.Error, message);
        Event(module, Health.Error, message);
    }

    public void Dispatch(string module, Action handler)
    {
        try { handler(); }
        catch (Exception error) { Failure(module, error); }
    }

    public async Task DispatchAsync(string module, Func<Task> handler)
    {
        try { await handler(); }
        catch (Exception error) { Failure(module, error); }
    }
}

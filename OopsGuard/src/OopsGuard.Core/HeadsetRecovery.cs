using System.Text.Json.Serialization;

namespace OopsGuard.Core;

public sealed record HeadsetLevel(float Scalar, bool Muted);

// Implementations must bind and validate the exact active physical Bluetooth
// headset before reading/writing. There is deliberately no "default device".
public interface IHeadsetLevels
{
    HeadsetLevel ReadHeadset(string id);
    void RestoreHeadset(string id, HeadsetLevel level);
}

public sealed record HeadsetSnapshot
{
    [JsonRequired] public required Guid Activation { get; init; }
    [JsonRequired] public required string EndpointId { get; init; }
    [JsonRequired] public required DateTimeOffset CapturedAt { get; init; }
    [JsonRequired] public required float Scalar { get; init; }
    [JsonRequired] public required bool Muted { get; init; }
}

public sealed record CycleAction(bool Pause, bool Restore, TimeSpan? CheckAt);

// Only a live offline observation authorizes volume restoration. A callback
// edge alone may pause media, but cannot authorize an endpoint volume write.
public sealed class HeadsetCycle
{
    public static readonly TimeSpan Settle = TimeSpan.FromSeconds(3);
    private bool? lastOnline;
    private bool outage, confirmedOffline;
    private TimeSpan? due;

    public CycleAction Observe(bool online, bool edge, TimeSpan now)
    {
        bool pause = lastOnline == true && (!online || edge) && !outage;
        if (!online || edge)
        {
            outage = true;
            confirmedOffline |= !online;
            due = null;
        }
        lastOnline = online;
        if (!outage || !online) return new(pause, false, null);
        due ??= now + Settle;
        if (now < due) return new(pause, false, due);
        bool restore = confirmedOffline;
        outage = confirmedOffline = false;
        due = null;
        return new(pause, restore, null);
    }
}

public sealed class HeadsetRecovery(IHeadsetLevels levels, JsonFile<HeadsetSnapshot> file)
{
    private static void ValidateTarget(Settings config)
    {
        if (!config.AudioEnabled || config.HeadsetActivation == Guid.Empty ||
            string.IsNullOrWhiteSpace(config.Headset) || config.Speakers.Contains(config.Headset, StringComparer.OrdinalIgnoreCase))
            throw new InvalidOperationException("耳机目标或保护会话未经确认");
    }

    public void Capture(Settings config, DateTimeOffset now)
    {
        ValidateTarget(config);
        var level = levels.ReadHeadset(config.Headset);
        ValidateLevel(level.Scalar);
        file.Write(new() { Activation = config.HeadsetActivation, EndpointId = config.Headset,
            CapturedAt = now, Scalar = level.Scalar, Muted = level.Muted });
    }

    public HeadsetSnapshot ReadVerified(Settings config)
    {
        ValidateTarget(config);
        var snapshot = file.Read();
        if (snapshot.Activation != config.HeadsetActivation || snapshot.EndpointId != config.Headset ||
            snapshot.CapturedAt == default)
            throw new InvalidDataException("快照不属于当前端点或本次启用");
        ValidateLevel(snapshot.Scalar);
        return snapshot;
    }

    public void Restore(Settings config)
    {
        var snapshot = ReadVerified(config);
        levels.RestoreHeadset(config.Headset, new(snapshot.Scalar, snapshot.Muted));
    }

    private static void ValidateLevel(float scalar)
    {
        if (!float.IsFinite(scalar) || scalar < 0 || scalar > 1)
            throw new InvalidDataException("耳机主音量标量无效");
    }
}

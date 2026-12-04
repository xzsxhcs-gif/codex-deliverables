using System.Net.NetworkInformation;
using Windows.Networking.Connectivity;
using Profiles = Windows.Networking.Connectivity.NetworkInformation;

namespace OopsGuard.Desktop.Platform;

internal sealed record HotspotLink(string Ssid, NetworkInterface Interface, ConnectionProfile Profile);

internal static class Hotspot
{
    public static async Task<HotspotLink?> FindAsync(string target)
    {
        var interfaces = NetworkInterface.GetAllNetworkInterfaces()
            .Where(n => n.OperationalStatus == OperationalStatus.Up &&
                        n.NetworkInterfaceType == NetworkInterfaceType.Wireless80211)
            .ToDictionary(n => Guid.Parse(n.Id));
        var checkedAdapters = new HashSet<Guid>();
        foreach (var known in Profiles.GetConnectionProfiles())
        {
            var adapter = known.NetworkAdapter;
            if (adapter == null || !interfaces.TryGetValue(adapter.NetworkAdapterId, out var nic)
                || !checkedAdapters.Add(adapter.NetworkAdapterId)) continue;
            var live = await adapter.GetConnectedProfileAsync();
            if (live?.IsWlanConnectionProfile != true) continue;
            var name = live.WlanConnectionProfileDetails.GetConnectedSsid();
            if (string.Equals(target, name, StringComparison.Ordinal)) return new(name, nic, live);
        }
        return null;
    }

    public static MeterSample Read(HotspotLink link)
    {
        var stats = link.Interface.GetIPStatistics();
        return new(DateTimeOffset.Now, stats.BytesReceived, stats.BytesSent);
    }

    public static async Task<string> ApplicationsAsync(ConnectionProfile profile, DateTimeOffset start)
    {
        var states = new NetworkUsageStates { Roaming = TriStates.DoNotCare, Shared = TriStates.DoNotCare };
        var rows = await profile.GetAttributedNetworkUsageAsync(start, DateTimeOffset.Now, states);
        var sorted = rows.OrderByDescending(x => (decimal)x.BytesReceived + x.BytesSent);
        return rows.Count == 0 ? "Windows 未返回本次连接的应用明细。" :
            string.Join(Environment.NewLine, sorted.Select(x =>
                $"{(string.IsNullOrWhiteSpace(x.AttributionName) ? x.AttributionId : x.AttributionName)}    " +
                $"↓ {x.BytesReceived / 1048576d:N2} MiB    ↑ {x.BytesSent / 1048576d:N2} MiB"));
    }
}

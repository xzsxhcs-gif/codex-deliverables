namespace OopsGuard.Core;

public enum TransportEvidence { Bluetooth, Other, Excluded, Missing, Malformed, Unreadable }

public static class HeadsetIdentity
{
    // ControllerDeviceId is authoritative when present. InstanceId is a fallback.
    public static TransportEvidence Classify(object? controller, object? instance,
        Func<string, IEnumerable<string>> ancestors)
    {
        if (instance != null && controller != null)
        {
            var secondary = ClassifyOne(instance, _ => []);
            if (secondary is TransportEvidence.Malformed or TransportEvidence.Excluded) return secondary;
        }
        return ClassifyOne(controller ?? instance, ancestors);
    }

    private static TransportEvidence ClassifyOne(object? value, Func<string, IEnumerable<string>> ancestors)
    {
        if (value is null) return TransportEvidence.Missing;
        if (value is not string id) return TransportEvidence.Malformed;
        if (id.StartsWith('{'))
        {
            int end = id.IndexOf("}.", StringComparison.Ordinal);
            if (end < 2 || !id.AsSpan(1, end - 1).ContainsOnlyAsciiDigits())
                return TransportEvidence.Malformed;
            id = id[(end + 2)..];
        }
        var result = Parse(id);
        if (result != TransportEvidence.Other) return result;
        foreach (var parent in ancestors(id))
        {
            result = Parse(parent);
            if (result != TransportEvidence.Other) return result;
        }
        return TransportEvidence.Other;
    }

    private static bool ContainsOnlyAsciiDigits(this ReadOnlySpan<char> value)
    {
        foreach (char c in value) if (!char.IsAsciiDigit(c)) return false;
        return true;
    }

    private static TransportEvidence Parse(string path)
    {
        var parts = path.Split('\\');
        string bus = parts[0].ToUpperInvariant();
        if (parts.Length is < 2 or > 3 || parts.Any(string.IsNullOrWhiteSpace) ||
            path.Any(char.IsControl) || path.Contains('/') || path.Trim() != path ||
            !bus.All(c => char.IsAsciiLetterOrDigit(c) || c == '_'))
            return TransportEvidence.Malformed;
        if (bus is "INTELAUDIO" or "ROOT") return TransportEvidence.Excluded;
        return bus is "BTHENUM" or "BTHLE" or "BTHHFENUM" or "BTH"
            ? TransportEvidence.Bluetooth : TransportEvidence.Other;
    }

    public static void Require(string requested, string actual, bool render, bool active,
        TransportEvidence transport, object? form)
    {
        string? reason = requested != actual || !render ? "目标端点身份不匹配" :
            !active ? "端点尚未就绪" :
            transport == TransportEvidence.Unreadable ? "设备属性读取失败" :
            transport == TransportEvidence.Malformed ? "设备标识规范化失败" :
            transport == TransportEvidence.Missing || form is null ? "缺少设备属性" :
            transport != TransportEvidence.Bluetooth || !(form is 3 or 5 or 3u or 5u)
                ? "设备不是可确认的物理蓝牙耳机" : null;
        if (reason != null) throw new HeadsetIdentityException(reason);
    }
}

public sealed class HeadsetIdentityException(string reason) : InvalidOperationException(reason);

using System.Runtime.InteropServices;
using NAudio.CoreAudioApi;

namespace OopsGuard.Desktop.Platform;

// Windows exposes the current role via MMDevice publicly. This optional
// compatibility adapter uses the desktop PolicyConfig ABI for its setter.
internal static class DefaultRoute
{
    [ComImport, Guid("F8679F50-850A-41CF-9C72-430F290290C8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IPolicyConfig
    {
        void GetMixFormat(); void GetDeviceFormat(); void ResetDeviceFormat();
        void SetDeviceFormat(); void GetProcessingPeriod(); void SetProcessingPeriod();
        void GetShareMode(); void SetShareMode(); void GetPropertyValue(); void SetPropertyValue();
        [PreserveSig] int SetDefaultEndpoint([MarshalAs(UnmanagedType.LPWStr)] string id, Role role);
    }
    public static void RestoreMultimedia(string headset)
    {
        var type = Type.GetTypeFromCLSID(new Guid("870AF99C-171D-4F9E-AF0D-E63DF40C2BC9"), true)!;
        var client = (IPolicyConfig)Activator.CreateInstance(type)!;
        try { Marshal.ThrowExceptionForHR(client.SetDefaultEndpoint(headset, Role.Multimedia)); }
        finally { Marshal.ReleaseComObject(client); }
    }
}

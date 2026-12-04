namespace OopsGuard.Core;

// Only reclaim a role the headset actually held before this disconnection.
public sealed class ReconnectPolicy
{
    private bool? wasOnline;
    private bool ownedDefault, awaitingReturn;
    public bool Observe(Settings settings, AudioSnapshot snapshot, bool edge)
    {
        bool online = snapshot.Outputs.Any(d => d.Id == settings.Headset && d.Active);
        if (wasOnline == true && (!online || edge)) awaitingReturn = ownedDefault;
        bool returning = online && (wasOnline == false || edge);
        bool restore = settings.RestoreHeadsetRoute && returning && awaitingReturn &&
            settings.Speakers.Contains(snapshot.DefaultId);
        if (online) { ownedDefault = snapshot.DefaultId == settings.Headset; awaitingReturn = false; }
        else if (snapshot.DefaultId != null && snapshot.DefaultId != settings.Headset &&
                 !settings.Speakers.Contains(snapshot.DefaultId)) awaitingReturn = false;
        wasOnline = online;
        return restore;
    }
}

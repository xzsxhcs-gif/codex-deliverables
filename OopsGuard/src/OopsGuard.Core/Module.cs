namespace OopsGuard.Core;

public interface IGuardModule : IDisposable
{
    string Name { get; }
    void Configure();
}

using System.Threading;
using System.Windows;

namespace OopsGuard.Desktop;

public partial class App : Application
{
    private Mutex? singleton;
    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        if (e.Args.Contains("--ui-smoke"))
        {
            RunSmoke();
            return;
        }
        singleton = new Mutex(true, @"Local\OopsGuard.Desktop.v1", out bool owner);
        if (!owner)
        {
            MessageBox.Show("OopsGuard 已在运行。请从系统托盘打开。", "OopsGuard");
            Shutdown();
            return;
        }
        try
        {
            var window = new MainWindow();
            MainWindow = window;
            if (!e.Args.Contains("--tray")) window.Show();
        }
        catch (Exception error)
        {
            MessageBox.Show("启动失败：" + error.Message + "\n请检查 %LOCALAPPDATA%\\OopsGuard。已有恢复记录会保留。", "OopsGuard");
            Shutdown(1);
        }
    }
    private void RunSmoke()
    {
        var folder = Path.Combine(Path.GetTempPath(), "OopsGuard-Smoke-" + Guid.NewGuid().ToString("N"));
        try
        {
            var window = new MainWindow(folder);
            window.Show();
            window.Smoke();
            Shutdown(0);
        }
        catch (Exception error)
        {
            Console.Error.WriteLine(error);
            Shutdown(1);
        }
        finally { if (Directory.Exists(folder)) Directory.Delete(folder, true); }
    }

    protected override void OnExit(ExitEventArgs e) { singleton?.Dispose(); base.OnExit(e); }
}

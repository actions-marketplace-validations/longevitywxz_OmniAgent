using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
using System.Windows.Forms;

[assembly: AssemblyTitle("OmniAgent Studio Setup")]
[assembly: AssemblyProduct("OmniAgent Studio")]
[assembly: AssemblyVersion("BUILD_VERSION.0")]

internal static class Setup {
    private const string Version = "BUILD_VERSION";

    private static void Shortcut(string name, string path, string root) {
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link = shell.CreateShortcut(Path.Combine(name, "OmniAgent " + Version + ".lnk"));
        link.TargetPath = path;
        link.WorkingDirectory = root;
        link.IconLocation = Path.Combine(root,"runtime","python.exe");
        link.Save();
    }

    [STAThread]
    private static int Main(string[] args) {
        bool portable = args.Length == 2 && args[0] == "--portable";
        if (!portable && args.Length != 0) return 2;
        try {
            string root = portable ? Path.GetFullPath(args[1]) :
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "Programs", "OmniAgent", Version);
            string launch = Path.Combine(root, "OmniAgent.cmd");
            if (Directory.Exists(root) || File.Exists(root))
                throw new IOException("目录已存在。请打开 OmniAgent.cmd 或先卸载同版本。\nTarget already exists. Open OmniAgent.cmd or uninstall this version first.\n" + root);
            if (!portable && MessageBox.Show(
                "为当前用户安装并启动 OmniAgent Studio " + Version + "？\n"
                + "离线安装，添加开始菜单快捷方式。卸载时关闭工作台，在以下目录运行 Uninstall.cmd。\n\n"
                + root + "\n\nInstall offline for this user, add a Start menu shortcut and launch?\nTo remove, close Studio and run Uninstall.cmd in this folder.",
                "OmniAgent Studio", MessageBoxButtons.OKCancel, MessageBoxIcon.Information) != DialogResult.OK) return 0;
            string staging = root + ".partial-" + Guid.NewGuid().ToString("N");
            Directory.CreateDirectory(staging);
            using (Stream payload = Assembly.GetExecutingAssembly().GetManifestResourceStream("OmniAgent.zip"))
            using (ZipArchive archive = new ZipArchive(payload, ZipArchiveMode.Read))
                archive.ExtractToDirectory(staging);
            Directory.Move(staging, root);
            if (!portable) {
                string start = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
                try {
                    Shortcut(start, launch, root);
                    File.WriteAllText(Path.Combine(root, "menu.txt"), Version);
                }
                catch (Exception e) {
                    MessageBox.Show("无法创建开始菜单快捷方式，请直接运行 OmniAgent.cmd。\nInstalled in " + root + ". Start menu shortcut unavailable.\n" + e.Message, "OmniAgent Studio");
                }
                Process.Start(new ProcessStartInfo(launch) { WorkingDirectory = root, UseShellExecute = true });
            }
            return 0;
        } catch (Exception e) {
            if (!portable) MessageBox.Show(e.Message, "OmniAgent Studio", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}

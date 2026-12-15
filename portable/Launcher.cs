using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Froggo Browser")]
[assembly: AssemblyProduct("Froggo Browser")]
[assembly: AssemblyDescription("Windows launcher for Froggo Browser")]
[assembly: AssemblyVersion("0.3.3.0")]
[assembly: AssemblyFileVersion("0.3.3.0")]

internal static class Launcher
{
    static readonly string Source = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "Source");
    static readonly string Runtime = Path.Combine(Source, "runtime");

    static ProcessStartInfo Python(string executable, string script)
    {
        return new ProcessStartInfo(Path.Combine(Runtime, executable), script) {
            WorkingDirectory = Source, UseShellExecute = false, CreateNoWindow = true
        };
    }

    static void Setup()
    {
        using (var dialog = new Form())
        using (var worker = new BackgroundWorker())
        {
            dialog.Text = "Froggo Browser";
            dialog.Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            dialog.StartPosition = FormStartPosition.CenterScreen;
            dialog.FormBorderStyle = FormBorderStyle.FixedDialog;
            dialog.ControlBox = false;
            dialog.AutoScaleMode = AutoScaleMode.Dpi;
            dialog.ClientSize = new Size(510, 170);
            dialog.BackColor = Color.White;
            var title = new Label { Text = "Preparing Froggo", Left = 24, Top = 18,
                Width = 460, Height = 38, Font = new Font("Segoe UI", 16, FontStyle.Bold),
                ForeColor = Color.FromArgb(22, 98, 62) };
            var status = new Label { Text = "Checking your installation...", Left = 26, Top = 64,
                Width = 460, Height = 25, Font = new Font("Segoe UI", 10), AutoEllipsis = true };
            var progress = new ProgressBar { Left = 26, Top = 96, Width = 458, Height = 12,
                Style = ProgressBarStyle.Marquee };
            var info = new Label { Text = "First use requires internet and about 259 MB of downloads.",
                Left = 26, Top = 122, Width = 460, Height = 32, Font = new Font("Segoe UI", 9) };
            dialog.Controls.AddRange(new Control[] { title, status, progress, info });
            Exception failure = null;
            worker.WorkerReportsProgress = true;
            worker.ProgressChanged += (s, e) => status.Text = (string)e.UserState;
            worker.DoWork += delegate {
                var start = Python("python.exe", "bootstrap.py");
                start.RedirectStandardOutput = true;
                using (var process = Process.Start(start)) {
                    string line, last = "";
                    while ((line = process.StandardOutput.ReadLine()) != null) {
                        last = line;
                        worker.ReportProgress(0, line);
                    }
                    process.WaitForExit();
                    if (process.ExitCode != 0)
                        throw new Exception("Setup failed. Check your connection and disk space, then retry.\n" + last);
                }
                File.WriteAllText(Path.Combine(Runtime, "ready"), "ready");
            };
            worker.RunWorkerCompleted += (s, e) => { failure = e.Error; dialog.Close(); };
            dialog.Shown += delegate { worker.RunWorkerAsync(); };
            dialog.ShowDialog();
            if (failure != null) throw failure;
        }
    }

    [STAThread]
    static int Main(string[] args)
    {
        bool check = args.Length == 1 && args[0] == "--check";
        try {
            Application.EnableVisualStyles();
            foreach (string name in new [] { "froggo.py", "start_portable.py", "bootstrap.py",
                                             "runtime/python.exe", "runtime/pythonw.exe" }) {
                if (!File.Exists(Path.Combine(Source, name)))
                    throw new Exception("Use Extract All on the complete Froggo ZIP. Keep Froggo.exe beside the Source folder.");
            }
            using (var gate = new Mutex(false, @"Local\FroggoSetup-" + Application.ExecutablePath.GetHashCode().ToString("X"))) {
                try { if (!gate.WaitOne(0)) return 2; }
                catch (AbandonedMutexException) { }
                try {
                    if (!File.Exists(Path.Combine(Runtime, "ready")) ||
                        !File.Exists(Path.Combine(Runtime, @"packages\PySide6\QtWebEngineCore.pyd")))
                        Setup();
                } finally { gate.ReleaseMutex(); }
            }
            if (check) {
                using (var test = Process.Start(Python("python.exe", "bootstrap.py"))) {
                    test.WaitForExit();
                    return test.ExitCode;
                }
            }
            using (var launch = Process.Start(Python("pythonw.exe", "start_portable.py"))) {
                launch.WaitForExit();
                if (launch.ExitCode != 0) throw new Exception("Froggo could not start. Try extracting the ZIP into a fresh folder.");
            }
            return 0;
        } catch (Exception error) {
            if (!check) MessageBox.Show(error.Message, "Froggo Browser", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}

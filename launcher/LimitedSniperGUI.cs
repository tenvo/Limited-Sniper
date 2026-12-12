// "Limited-Sniper GUI.exe": opens gui.py with Python, without a console window.
// Rebuild with launcher\build.bat (uses the C# compiler that comes with Windows).
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("Limited-Sniper GUI")]
[assembly: AssemblyProduct("pancake fan club Limited Sniper")]
[assembly: AssemblyDescription("Opens the pancake fan club Limited Sniper window")]
[assembly: AssemblyVersion("1.0.0.0")]

static class Launcher
{
    const string Title = "pancake fan club";

    [STAThread]
    static int Main(string[] args)
    {
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        string script = Path.Combine(dir, "app", "gui.py");
        if (!File.Exists(script))
        {
            MessageBox.Show("app\\gui.py was not found next to this launcher:\n" + dir +
                            "\n\nKeep Limited-Sniper GUI.exe in the sniper folder.", Title,
                            MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }

        string extra = "";
        foreach (string a in args) extra += " \"" + a.Replace("\"", "\\\"") + "\"";

        foreach (string exe in new[] { "pythonw", "pyw", "python" })
        {
            Process p;
            try
            {
                var psi = new ProcessStartInfo(exe, "\"" + script + "\"" + extra)
                {
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    WorkingDirectory = dir,
                };
                p = Process.Start(psi);
            }
            catch (System.ComponentModel.Win32Exception)
            {
                continue; // not installed under this name, try the next one
            }
            // If it closes straight away, something is wrong (e.g. a missing package): say so.
            if (p != null && p.WaitForExit(4000) && p.ExitCode != 0)
            {
                MessageBox.Show("The sniper closed right after starting (exit code " + p.ExitCode + ").\n\n" +
                                "Open PowerShell in this folder and run:\n    python app\\gui.py\nto see the error. " +
                                "Usually it's a missing package:\n    python -m pip install -r app\\requirements.txt",
                                Title, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return 1;
            }
            return 0;
        }

        MessageBox.Show("Python wasn't found.\n\nInstall Python 3 from python.org (tick \"Add python.exe to PATH\"), " +
                        "then run this again.", Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
        return 1;
    }
}

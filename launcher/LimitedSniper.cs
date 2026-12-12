// "Limited-Sniper.exe": runs the terminal version (sniper.py) in a console window.
// Rebuild with launcher\build.bat (uses the C# compiler that comes with Windows).
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;

[assembly: AssemblyTitle("Limited-Sniper")]
[assembly: AssemblyProduct("pancake fan club Limited Sniper")]
[assembly: AssemblyDescription("Runs the pancake fan club Limited Sniper in a console window")]
[assembly: AssemblyVersion("1.0.0.0")]

static class Launcher
{
    static int Main(string[] args)
    {
        Console.Title = "pancake fan club";
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        string script = Path.Combine(dir, "app", "sniper.py");
        if (!File.Exists(script))
        {
            Console.WriteLine("app\\sniper.py was not found next to this launcher:\n  " + dir +
                              "\nKeep Limited-Sniper.exe in the sniper folder.");
            return Pause(1);
        }

        string extra = "";
        foreach (string a in args) extra += " \"" + a.Replace("\"", "\\\"") + "\"";

        // Ctrl+C goes to Python too (same console): it stops cleanly, then we show the pause.
        Console.CancelKeyPress += (s, e) => { e.Cancel = true; };

        foreach (string exe in new[] { "python", "py" })
        {
            Process p;
            try
            {
                var psi = new ProcessStartInfo(exe, "\"" + script + "\"" + extra)
                {
                    UseShellExecute = false,   // runs in this same console window
                    WorkingDirectory = dir,
                };
                psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
                p = Process.Start(psi);
            }
            catch (System.ComponentModel.Win32Exception)
            {
                continue; // not installed under this name, try the next one
            }
            p.WaitForExit();
            Console.WriteLine();
            Console.WriteLine(p.ExitCode == 0 ? "Sniper finished." : "Sniper stopped (exit code " + p.ExitCode + ").");
            return Pause(p.ExitCode);
        }

        Console.WriteLine("Python wasn't found.\nInstall Python 3 from python.org (tick \"Add python.exe to PATH\"), then run this again.");
        return Pause(1);
    }

    // Keep the window open so the last messages can be read.
    static int Pause(int code)
    {
        Console.WriteLine("Press any key to close this window.");
        try { Console.ReadKey(true); } catch (InvalidOperationException) { } // no keyboard (redirected input)
        return code;
    }
}

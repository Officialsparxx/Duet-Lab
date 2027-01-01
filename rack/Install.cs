using System;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using System.Windows.Forms;

[assembly: AssemblyTitle("Install Duet Rack")]
[assembly: AssemblyProduct("Duet Rack")]
[assembly: AssemblyCompany("Duet Lab")]
[assembly: AssemblyVersion("0.1.0.0")]

internal static class RackSetup
{
    static readonly string[] Names = { "Duet Rack FX.vst3", "Duet Rack Instrument.vst3" };
    const string Title = "Duet Rack 0.1.0    •    VST3 x64";
    static Stream Asset(string name)
    {
        Stream s = Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
        if (s == null) throw new InvalidDataException("Missing embedded module.");
        return s;
    }
    static string Hash(Stream s)
    {
        using (var h = SHA256.Create()) return BitConverter.ToString(h.ComputeHash(s));
    }
    static void CheckFolder(DirectoryInfo folder)
    {
        if (folder.Parent != null) CheckFolder(folder.Parent);
        if (!folder.Exists || (folder.Attributes & FileAttributes.ReparsePoint) != 0)
            throw new IOException("Expected an existing local directory at " + folder.FullName);
    }
    static bool Matches(string file, string hash)
    {
        if (!File.Exists(file)) return false;
        if ((File.GetAttributes(file) & FileAttributes.ReparsePoint) != 0)
            throw new IOException("A linked file already exists at " + file);
        using (var f = File.OpenRead(file)) return Hash(f) == hash;
    }
    [STAThread]
    static int Main()
    {
        try
        {
            string target = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonProgramFiles), "VST3");
            CheckFolder(new DirectoryInfo(target));
            string[] hashes = new string[Names.Length];
            for (int i = 0; i < Names.Length; ++i)
            {
                using (Stream s = Asset(Names[i])) hashes[i] = Hash(s);
                string dest = Path.Combine(target, Names[i]);
                if (Directory.Exists(dest) || (File.Exists(dest) && !Matches(dest, hashes[i])))
                    throw new IOException("An existing plug-in will be preserved.\n" + dest);
            }
            for (int i = 0; i < Names.Length; ++i)
            {
                string dest = Path.Combine(target, Names[i]);
                if (Matches(dest, hashes[i])) continue;
                string temp = Path.Combine(target, ".duet-rack-" + Guid.NewGuid().ToString("N") + ".tmp");
                bool created = false;
                try
                {
                    using (Stream s = Asset(Names[i]))
                    using (var f = new FileStream(temp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                    {
                        created = true;
                        s.CopyTo(f);
                        f.Flush(true);
                    }
                    if (!Matches(temp, hashes[i])) throw new IOException("Copy verification failed.");
                    File.Move(temp, dest);
                    created = false;
                }
                finally { if (created) File.Delete(temp); }
            }
            MessageBox.Show("Duet Rack FX and Duet Rack Instrument are installed.\n\n" +
                "In FL Studio, open Options > Manage plugins and find new plug-ins. Leave rescanning verified plug-ins off.\n\n" +
                "Select Link inside any rack that you want to control locally.",Title,MessageBoxButtons.OK,MessageBoxIcon.Information);
            return 0;
        }
        catch (Exception e)
        {
            MessageBox.Show(e.Message, Title, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return 1;
        }
    }
}
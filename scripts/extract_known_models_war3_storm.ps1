$ErrorActionPreference = "Stop"

$stormDll = "E:\software\WarcraftIII1.26a\WarcraftIII 1.26a\Storm.dll"
$war3BasePath = "E:\software\WarcraftIII1.26a\WarcraftIII 1.26a"
$outputRoot = "E:\dota_mobile\war3_dota_study\models\original"

$files = @(
    "Units\Human\Rifleman\Rifleman.mdx",
    "Units\Human\Rifleman\Rifleman.blp",
    "Units\Human\Footman\Footman.mdx",
    "Units\Human\Footman\Footman.blp",
    "Units\Orc\Grunt\Grunt.mdx",
    "Units\Orc\Grunt\Grunt.blp"
)

$source = @"
using System;
using System.IO;
using System.Runtime.InteropServices;

public static class War3StormFile {
    [DllImport(@"$stormDll", EntryPoint="?SetBasePath@SFile@@SGHPBD@Z", CharSet=CharSet.Ansi, SetLastError=true)]
    private static extern int SetBasePath(string basePath);

    [DllImport(@"$stormDll", EntryPoint="?Open@SFile@@SGKPBDPAPAV1@@Z", CharSet=CharSet.Ansi, SetLastError=true)]
    private static extern uint Open(string filename, out IntPtr file);

    [DllImport(@"$stormDll", EntryPoint="?Close@SFile@@SGKPAV1@@Z", SetLastError=true)]
    private static extern uint Close(IntPtr file);

    [DllImport(@"$stormDll", EntryPoint="?GetFileSize@SFile@@SGKPAV1@PAK@Z", SetLastError=true)]
    private static extern uint GetFileSize(IntPtr file, out uint fileSizeHigh);

    [DllImport(@"$stormDll", EntryPoint="?Read@SFile@@SGKPAV1@PAXKPAKPAUSOVERLAPPED@@PAU_TASYNCPARAMBLOCK@@@Z", SetLastError=true)]
    private static extern uint Read(IntPtr file, byte[] buffer, uint bytesToRead, out uint bytesRead, IntPtr overlapped, IntPtr asyncBlock);

    public static void Configure(string basePath) {
        int result = SetBasePath(basePath);
        Console.WriteLine("SET_BASE_PATH result=" + result + " path=" + basePath);
    }

    public static bool Extract(string internalPath, string outputRoot) {
        IntPtr file;
        uint openResult = Open(internalPath, out file);
        if (openResult == 0 || file == IntPtr.Zero) {
            Console.WriteLine("MISS " + internalPath + " openResult=" + openResult);
            return false;
        }

        try {
            uint high;
            uint size = GetFileSize(file, out high);
            if (high != 0 || size == 0xFFFFFFFF || size == 0) {
                Console.WriteLine("BAD_SIZE " + internalPath + " size=" + size + " high=" + high);
                return false;
            }

            byte[] buffer = new byte[size];
            uint read;
            uint readResult = Read(file, buffer, size, out read, IntPtr.Zero, IntPtr.Zero);
            if (readResult == 0 || read != size) {
                Console.WriteLine("READ_FAIL " + internalPath + " result=" + readResult + " read=" + read + " size=" + size);
                return false;
            }

            string outPath = Path.Combine(
                outputRoot,
                internalPath.Replace('/', Path.DirectorySeparatorChar).Replace('\\', Path.DirectorySeparatorChar)
            );
            Directory.CreateDirectory(Path.GetDirectoryName(outPath));
            File.WriteAllBytes(outPath, buffer);
            Console.WriteLine("EXTRACTED " + internalPath + " bytes=" + read);
            return true;
        } finally {
            Close(file);
        }
    }
}
"@

Add-Type -TypeDefinition $source
[War3StormFile]::Configure($war3BasePath)

foreach ($file in $files) {
    [void][War3StormFile]::Extract($file, $outputRoot)
}

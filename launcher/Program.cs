using System.Diagnostics;
using System.Drawing;
using System.Text;
using System.Windows.Forms;

internal static class Program
{
    [STAThread]
    static void Main(string[] args)
    {
        if (args.Contains("--check-package"))
        {
            Environment.ExitCode = new[]{"app.py","index.html","setup.ps1","setup-vroid.ps1","setup-ai.ps1","setup-anime.ps1","setup-seethrough.ps1"}
                .All(p=>File.Exists(Path.Combine(AppContext.BaseDirectory,p))) ? 0 : 2;
            return;
        }
        ApplicationConfiguration.Initialize();
        Application.Run(new Launcher());
    }
}

internal sealed class Launcher : Form
{
    private readonly string root = AppContext.BaseDirectory;
    private readonly TextBox source = new(){Dock=DockStyle.Fill};
    private readonly TextBox log = new(){Dock=DockStyle.Fill,Multiline=true,ReadOnly=true,ScrollBars=ScrollBars.Vertical,Font=new Font("Consolas",10)};
    private readonly Label status = new(){AutoSize=true,Text="準備状況を確認してください。"};
    private readonly ProgressBar progress = new(){Dock=DockStyle.Fill,Maximum=5};
    private readonly Button choose = new(){Text="参照…",AutoSize=true};
    private readonly Button setup = new(){Text="セットアップ",AutoSize=true};
    private readonly Button start = new(){Text="アプリを起動",AutoSize=true};
    private readonly Button stop = new(){Text="停止",AutoSize=true,Enabled=false};
    private readonly Button output = new(){Text="出力フォルダ",AutoSize=true};
    private readonly Button logs = new(){Text="ログフォルダ",AutoSize=true};
    private readonly CheckBox anime = new(){Text="イラスト解析もセットアップ（CUDA対応GPU）",Checked=true,AutoSize=true};
    private Process? app;
    private bool busy;
    private readonly object logLock=new();
    private string LogPath=>Path.Combine(root,"logs","launcher.log");

    public Launcher()
    {
        Text="VLOID — ローカルアバター制作";
        Size=new Size(900,620); MinimumSize=new Size(740,480);
        StartPosition=FormStartPosition.CenterScreen;
        Font=new Font("Yu Gothic UI",10);
        var layout=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(20),ColumnCount=1,RowCount=8};
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute,24));
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent,100));
        layout.Controls.Add(new Label{Text="VLOID",Font=new Font("Yu Gothic UI",24,FontStyle.Bold),AutoSize=true},0,0);
        layout.Controls.Add(new Label{Text="開発版  /  画像から編集可能なVRoidへ  /  実機生成未検証",AutoSize=true},0,1);
        var picker=new TableLayoutPanel{Dock=DockStyle.Top,AutoSize=true,ColumnCount=3};
        picker.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        picker.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        picker.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        picker.Controls.Add(new Label{Text="VRoid Studioのフォルダ",AutoSize=true,Anchor=AnchorStyles.Left});
        picker.Controls.Add(source);picker.Controls.Add(choose);
        layout.Controls.Add(picker,0,2);
        layout.Controls.Add(anime,0,3);
        var buttons=new FlowLayoutPanel{Dock=DockStyle.Top,AutoSize=true};
        buttons.Controls.AddRange(new Control[]{setup,start,stop,output,logs});
        layout.Controls.Add(buttons,0,4);
        layout.Controls.Add(progress,0,5);
        layout.Controls.Add(status,0,6);
        layout.Controls.Add(log,0,7);
        Controls.Add(layout);
        choose.Click+=(_,_)=>{using var dialog=new FolderBrowserDialog{Description="正規のVRoid Studioがあるフォルダを選択"};if(dialog.ShowDialog(this)==DialogResult.OK)source.Text=dialog.SelectedPath;};
        setup.Click+=async(_,_)=>await SetupAsync();
        start.Click+=async(_,_)=>await StartAsync();
        stop.Click+=(_,_)=>StopApp();
        output.Click+=(_,_)=>OpenFolder("output");
        logs.Click+=(_,_)=>OpenFolder("logs");
        FormClosing+=(_,e)=>{
            if(busy){e.Cancel=true;MessageBox.Show(this,"セットアップ中は終了できません。");return;}
            if(app!=null && !app.HasExited){
                if(MessageBox.Show(this,"アプリも終了しますか？生成中の処理は中断されます。","終了",MessageBoxButtons.YesNo)!=DialogResult.Yes){e.Cancel=true;return;}
                StopApp();
            }
        };
        RefreshButtons();
        Append("初回はセットアップを実行してください。モデル取得にネット接続が必要です。");
    }
    private string Local(string p)=>Path.Combine(root,p);
    private bool Running=>app!=null && !app.HasExited;
    private void RefreshButtons()
    {
        start.Enabled=!busy&&!Running&&File.Exists(Local(@"runtime\venv\Scripts\python.exe"));
        setup.Enabled=!busy&&!Running;
        stop.Enabled=Running;
        choose.Enabled=source.Enabled=anime.Enabled=!busy&&!Running;
    }
    private void Append(string text)
    {
        if(IsDisposed)return;
        if(InvokeRequired){try{BeginInvoke(new Action(()=>Append(text)));}catch(InvalidOperationException){}return;}
        var line=$"[{DateTime.Now:HH:mm:ss}] {text}{Environment.NewLine}";
        if(log.TextLength>200000)log.Clear();
        log.AppendText(line);
        try{lock(logLock){Directory.CreateDirectory(Local("logs"));File.AppendAllText(LogPath,line,Encoding.UTF8);}}catch(IOException){}
    }
    private ProcessStartInfo Info(string exe,IEnumerable<string> args)
    {
        Directory.CreateDirectory(Local(@"runtime\temp"));
        var info=new ProcessStartInfo(exe){WorkingDirectory=root,UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8};
        foreach(var a in args)info.ArgumentList.Add(a);
        info.Environment["TEMP"]=Local(@"runtime\temp");
        info.Environment["TMP"]=Local(@"runtime\temp");
        info.Environment["PYTHONNOUSERSITE"]="1";
        info.Environment["PYTHONDONTWRITEBYTECODE"]="1";
        info.Environment["PYTHONUTF8"]="1";
        info.Environment["PYTHONUNBUFFERED"]="1";
        return info;
    }
    private Process Launch(ProcessStartInfo info)
    {
        var p=new Process{StartInfo=info};
        p.OutputDataReceived+=(_,e)=>{if(e.Data!=null)Append(e.Data);};
        p.ErrorDataReceived+=(_,e)=>{if(e.Data!=null)Append(e.Data);};
        if(!p.Start())throw new InvalidOperationException("プロセスを開始できません。");
        p.BeginOutputReadLine();p.BeginErrorReadLine();return p;
    }
    private async Task SetupAsync()
    {
        var selected=source.Text.Trim();
        if(!Directory.Exists(selected)){MessageBox.Show(this,"正規VRoid Studioのフォルダを選択してください。");return;}
        var stages=new List<(string Script,string Label)> {("setup.ps1","基本ランタイム")};
        if(anime.Checked){stages.Add(("setup-anime.ps1","イラスト顔解析"));stages.Add(("setup-seethrough.ps1","パーツ分解"));}
        stages.Add(("setup-vroid.ps1","VRoid連携"));stages.Add(("setup-ai.ps1","ローカルAI"));
        busy=true;RefreshButtons();progress.Maximum=stages.Count;progress.Value=0;
        try{
            foreach(var stage in stages){
                status.Text=stage.Label+" を準備中";Append(status.Text);
                var script=Local(stage.Script);
                if(!File.Exists(script))throw new FileNotFoundException(script);
                var args=new List<string>{"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",script};
                if(stage.Script=="setup-vroid.ps1"){args.Add("-Source");args.Add(selected);}
                var ps=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System),@"WindowsPowerShell\v1.0\powershell.exe");
                using var p=Launch(Info(ps,args));
                await p.WaitForExitAsync();
                if(p.ExitCode!=0)throw new InvalidOperationException(stage.Label+" が失敗しました。終了コード: "+p.ExitCode);
                progress.Value++;
            }
            status.Text="セットアップ処理終了（実機生成は未検証）";Append(status.Text);
        }catch(Exception ex){status.Text="セットアップ失敗";Append(ex.Message);MessageBox.Show(this,ex.Message,"エラー");}
        finally{busy=false;RefreshButtons();}
    }
    private async Task StartAsync()
    {
        if(busy||Running)return;
        Process? started=null;
        try{
            started=Launch(Info(Local(@"runtime\venv\Scripts\python.exe"),new[]{Local("app.py")}));
            app=started;status.Text="操作画面をブラウザで起動中";RefreshButtons();
            await started.WaitForExitAsync();
            status.Text="アプリ終了 ("+started.ExitCode+")";Append(status.Text);
        }catch(Exception ex){status.Text="起動失敗";Append(ex.Message);}
        finally{if(app==started)app=null;started?.Dispose();if(!IsDisposed)RefreshButtons();}
    }
    private void StopApp()
    {
        try{if(Running)app!.Kill(entireProcessTree:true);}
        catch(Exception ex){Append(ex.Message);}
    }
    private void OpenFolder(string name)
    {
        var path=Local(name);Directory.CreateDirectory(path);
        Process.Start(new ProcessStartInfo(path){UseShellExecute=true});
    }
}

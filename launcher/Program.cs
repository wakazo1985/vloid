using System.Diagnostics;
using System.Drawing;
using System.Text;
using System.Windows.Forms;

internal static class Program
{
    internal static string? WriteLog(string path,string line)
    {
        try{
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            File.AppendAllText(path,line,Encoding.UTF8);
            return null;
        }catch(Exception ex) when(ex is IOException || ex is UnauthorizedAccessException){
            return ex.ToString();
        }
    }
    [STAThread]
    static void Main(string[] args)
    {
        if(args.Contains("--check-log-write"))
        {
            var dir=Path.Combine(AppContext.BaseDirectory,"r02-log-test-"+Guid.NewGuid().ToString("N"));
            try{
                Directory.CreateDirectory(dir);
                var file=Path.Combine(dir,"test.log");
                var normal=WriteLog(file,"test");
                var failed=WriteLog(Path.Combine(file,"impossible.log"),"test");
                Environment.ExitCode=normal==null && File.ReadAllText(file)=="test" && !string.IsNullOrWhiteSpace(failed)?0:3;
            }catch{Environment.ExitCode=4;}
            finally{if(Directory.Exists(dir))Directory.Delete(dir,true);}
            return;
        }
        if (args.Contains("--check-package"))
        {
            Environment.ExitCode = new[]{"app.py","index.html","setup.ps1","setup-vroid.ps1","setup-ai.ps1","setup-vrm-check.ps1","vrm-runtime-check.mjs","vrm-expression-check.mjs","vrm-rig-check.mjs","vrm-spring-check.mjs","vrm-mesh-check.mjs","vrm-streaming-check.mjs","streaming_validation.py","r09_streaming_record.py","physics_repair.py","face_landmark_validation.py","process_identity.py","ui_jobs.py","job_diagnostics.py","owned_process.py","analysis_task.py","diagnostic_export.py","native_validation.py","cold_validation.py","runtime_validation.py","setup-anime.ps1","setup-seethrough.ps1","tests/roadmap02_hardware.py","tests/roadmap14_acceptance.py"}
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
    private readonly Label logWarning = new(){AutoSize=true,ForeColor=Color.Firebrick,Visible=false};
    private readonly ProgressBar progress = new(){Dock=DockStyle.Fill,Maximum=5};
    private readonly Button choose = new(){Text="参照…",AutoSize=true};
    private readonly Button setup = new(){Text="セットアップ",AutoSize=true};
    private readonly Button start = new(){Text="アプリを起動",AutoSize=true};
    private readonly Button stop = new(){Text="停止",AutoSize=true,Enabled=false};
    private readonly Button diagnostics = new(){Text="実機診断（工程02）",AutoSize=true};
    private readonly Button acceptance = new(){Text="総合検証（工程14）",AutoSize=true};
    private readonly Button streamingRecord = new(){Text="配信検証記録（R09）",AutoSize=true};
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
        buttons.Controls.AddRange(new Control[]{setup,start,stop,diagnostics,acceptance,streamingRecord,output,logs});
        layout.Controls.Add(buttons,0,4);
        layout.Controls.Add(progress,0,5);
        var notices=new FlowLayoutPanel{Dock=DockStyle.Top,AutoSize=true,FlowDirection=FlowDirection.TopDown,WrapContents=false};
        notices.Controls.Add(status);notices.Controls.Add(logWarning);layout.Controls.Add(notices,0,6);
        layout.Controls.Add(log,0,7);
        Controls.Add(layout);
        choose.Click+=(_,_)=>{using var dialog=new FolderBrowserDialog{Description="正規のVRoid Studioがあるフォルダを選択"};if(dialog.ShowDialog(this)==DialogResult.OK)source.Text=dialog.SelectedPath;};
        setup.Click+=async(_,_)=>await SetupAsync();
        start.Click+=async(_,_)=>await StartAsync();
        stop.Click+=(_,_)=>StopApp();
        diagnostics.Click+=async(_,_)=>await DiagnosticsAsync();
        acceptance.Click+=async(_,_)=>await AcceptanceAsync();
        streamingRecord.Click+=async(_,_)=>await StreamingRecordAsync();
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
        diagnostics.Enabled=!busy&&!Running&&File.Exists(Local(@"runtime\venv\Scripts\python.exe"));
        acceptance.Enabled=diagnostics.Enabled;
        streamingRecord.Enabled=diagnostics.Enabled;
        choose.Enabled=source.Enabled=anime.Enabled=!busy&&!Running;
    }
    private void Append(string text)
    {
        var line=$"[{DateTimeOffset.UtcNow:O}] {text}{Environment.NewLine}";
        string? error;
        lock(logLock){error=Program.WriteLog(LogPath,line);}
        void ShowLine(){
            if(IsDisposed)return;
            if(log.TextLength>200000)log.Clear();
            log.AppendText(line);
            if(error!=null){
                logWarning.Text="ログ保存に失敗しました。画面のログを確認してください。";
                logWarning.Visible=true;
                log.AppendText(error+Environment.NewLine);
            }
        }
        if(IsDisposed)return;
        if(InvokeRequired){try{BeginInvoke((Action)ShowLine);}catch(InvalidOperationException){}return;}
        ShowLine();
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
        p.OutputDataReceived+=(_,e)=>{if(e.Data!=null)Append("[stdout] "+e.Data);};
        p.ErrorDataReceived+=(_,e)=>{if(e.Data!=null)Append("[stderr] "+e.Data);};
        if(!p.Start())throw new InvalidOperationException("プロセスを開始できません。");
        p.BeginOutputReadLine();p.BeginErrorReadLine();return p;
    }
    private async Task SetupAsync()
    {
        var selected=source.Text.Trim();
        if(!Directory.Exists(selected)){MessageBox.Show(this,"正規VRoid Studioのフォルダを選択してください。");return;}
        var stages=new List<(string Script,string Label)> {("setup.ps1","基本ランタイム")};
        if(anime.Checked){stages.Add(("setup-anime.ps1","イラスト顔解析"));stages.Add(("setup-seethrough.ps1","パーツ分解"));}
        stages.Add(("setup-vroid.ps1","VRoid連携"));stages.Add(("setup-ai.ps1","ローカルAI・VRM検証ランタイム"));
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
        }catch(Exception ex){status.Text="セットアップ失敗";Append(ex.ToString());MessageBox.Show(this,ex.Message,"エラー");}
        finally{busy=false;RefreshButtons();}
    }
    private async Task DiagnosticsAsync()
    {
        if(busy||Running)return;
        using var dialog=new Form{Text="工程02：実機診断",Size=new Size(480,200),StartPosition=FormStartPosition.CenterParent,FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,MinimizeBox=false};
        var panel=new FlowLayoutPanel{Dock=DockStyle.Fill,FlowDirection=FlowDirection.TopDown,Padding=new Padding(15),WrapContents=false};
        panel.Controls.Add(new Label{Text="セットアップ済みの専用VRoid環境と公式サンプルを使用します。",AutoSize=true});
        var native=new RadioButton{Text="VRoidネイティブ検査",Checked=true,AutoSize=true};
        var gpu=new RadioButton{Text="See-through GPU推論検査",AutoSize=true};
        var all=new RadioButton{Text="両方",AutoSize=true};
        panel.Controls.Add(native);panel.Controls.Add(gpu);panel.Controls.Add(all);
        var go=new Button{Text="検査を開始",DialogResult=DialogResult.OK,AutoSize=true};
        panel.Controls.Add(go);dialog.Controls.Add(panel);dialog.AcceptButton=go;
        if(dialog.ShowDialog(this)!=DialogResult.OK)return;
        var mode=all.Checked?"all":gpu.Checked?"gpu":"native";
        busy=true;RefreshButtons();status.Text="実機診断中（詳細は出力フォルダ）";
        try{
            using var p=Launch(Info(Local(@"runtime\venv\Scripts\python.exe"),new[]{Local(@"tests\roadmap02_hardware.py"),mode}));
            await p.WaitForExitAsync();
            status.Text=p.ExitCode==0?"選択した診断が終了（全工程合格ではありません）":"実機診断失敗（results.json とログを確認）";
            Append(status.Text);
        }catch(Exception ex){status.Text="診断失敗";Append(ex.ToString());}
        finally{busy=false;RefreshButtons();}
    }
    private string[]? SelectReferences(string title)
    {
        using var dialog=new OpenFileDialog{Title=title,Multiselect=true,Filter="画像ファイル|*.png;*.jpg;*.jpeg;*.webp",CheckFileExists=true};
        if(dialog.ShowDialog(this)!=DialogResult.OK)return null;
        if(dialog.FileNames.Length<2){MessageBox.Show(this,"2枚以上選択してください。");return null;}
        return dialog.FileNames;
    }
    private async Task AcceptanceAsync()
    {
        if(busy||Running)return;
        var photos=SelectReferences("工程14：人物写真を2枚以上選択");if(photos==null)return;
        var animeImages=SelectReferences("工程14：イラストを2枚以上選択");if(animeImages==null)return;
        var both=MessageBox.Show(this,"VRM 0.xも追加検証しますか？\nはい：1.0と0.xの両方\nいいえ：1.0のみ","出力形式",MessageBoxButtons.YesNoCancel);
        if(both==DialogResult.Cancel)return;
        var args=new List<string>{Local(@"tests\roadmap14_acceptance.py")};
        foreach(var p in photos){args.Add("--photo");args.Add(p);}
        foreach(var p in animeImages){args.Add("--anime");args.Add(p);}
        if(both==DialogResult.Yes)args.Add("--both-versions");
        busy=true;RefreshButtons();status.Text="総合検証中（工程ごとの進捗はログに表示）";
        try{
            using var p=Launch(Info(Local(@"runtime\venv\Scripts\python.exe"),args));
            await p.WaitForExitAsync();
            status.Text=p.ExitCode==0?"総合パイプライン検証終了（見た目の一致は別途確認）":"総合検証に失敗した項目があります";
            Append(status.Text);
            OpenFolder("output");
        }catch(Exception ex){status.Text="総合検証失敗";Append(ex.ToString());}
        finally{busy=false;RefreshButtons();}
    }
    private async Task StreamingRecordAsync()
    {
        if(busy||Running)return;
        using var dialog=new FolderBrowserDialog{Description="生成済みVRMのジョブフォルダを選択",SelectedPath=Local("output")};
        if(dialog.ShowDialog(this)!=DialogResult.OK)return;
        var folder=Path.GetFullPath(dialog.SelectedPath);
        if(!string.Equals(Path.GetDirectoryName(folder),Path.GetFullPath(Local("output")),StringComparison.OrdinalIgnoreCase)){
            MessageBox.Show(this,"output直下の生成ジョブを選択してください。");return;
        }
        var record=Path.Combine(folder,"r09-streaming-record.json");
        var create=!File.Exists(record);
        busy=true;RefreshButtons();
        try{
            using var p=Launch(Info(Local(@"runtime\venv\Scripts\python.exe"),new[]{Local("r09_streaming_record.py"),folder,create?"create":"verify"}));
            await p.WaitForExitAsync();
            if(create && p.ExitCode==0){
                status.Text="R09記録用テンプレートを作成（未測定）";
                Process.Start(new ProcessStartInfo(record){UseShellExecute=true});
            }else{
                status.Text=p.ExitCode==0?"記録の必須項目・ファイル照合完了（実機の自動合格ではありません）":"記録不足または照合エラー（ログを確認）";
                if(File.Exists(record))Process.Start(new ProcessStartInfo(folder){UseShellExecute=true});
            }
            Append(status.Text);
        }catch(Exception ex){status.Text="配信検証記録エラー";Append(ex.ToString());}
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
        }catch(Exception ex){status.Text="起動失敗";Append(ex.ToString());}
        finally{if(app==started)app=null;started?.Dispose();if(!IsDisposed)RefreshButtons();}
    }
    private void StopApp()
    {
        try{if(Running)app!.Kill(entireProcessTree:true);}
        catch(Exception ex){Append(ex.ToString());}
    }
    private void OpenFolder(string name)
    {
        var path=Local(name);Directory.CreateDirectory(path);
        Process.Start(new ProcessStartInfo(path){UseShellExecute=true});
    }
}

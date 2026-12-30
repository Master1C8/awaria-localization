using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace Awaria.QA;

public sealed class NativeCapture : MonoBehaviour
{
    private const BindingFlags Instance = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
    private static bool attached;
    private string destination;
    private string locale;
    private float deadline;
    private bool complete;
    private MonoBehaviour manager;
    private Keyboard keyboard;
    private string[] labels;

    public static void Attach()
    {
        string path = Environment.GetEnvironmentVariable("AWARIA_CAPTURE_DIR");
        if (attached || string.IsNullOrEmpty(path) || !File.Exists(Path.Combine(path, "batch.tsv"))) return;
        attached = true;
        var runner = new GameObject("Awaria native gallery");
        DontDestroyOnLoad(runner);
        runner.AddComponent<NativeCapture>().destination = path;
    }

    private static FieldInfo Field(object obj, string name)
    {
        for (var type = obj.GetType(); type != null; type = type.BaseType)
        {
            var field = type.GetField(name, Instance | BindingFlags.DeclaredOnly);
            if (field != null) return field;
        }
        return null;
    }

    private static T Get<T>(object obj, string name) => (T)(Field(obj,name) ?? throw new MissingFieldException(name)).GetValue(obj);
    private static void Set(object obj, string name, object value) => (Field(obj,name) ?? throw new MissingFieldException(name)).SetValue(obj,value);
    private static void Call(object obj, string name, params object[] args) =>
        (obj.GetType().GetMethod(name,Instance) ?? throw new MissingMethodException(name)).Invoke(obj,args);
    private static Scene Active => SceneManager.GetActiveScene();
    private static MonoBehaviour[] Components(Scene scene) =>
        Resources.FindObjectsOfTypeAll<MonoBehaviour>().Where(component =>
            component && component.gameObject.scene == scene).ToArray();
    private static MonoBehaviour Find(string name) => Components(Active).Single(component => component.GetType().Name == name);
    private void Log(string message) => File.AppendAllText(Path.Combine(destination,"capture.log"),
        (locale ?? "batch") + "\t" + message + "\n");

    private IEnumerator Start()
    {
        Application.logMessageReceived += OnException;
        if (Application.companyName != "AwariaCap") throw new InvalidOperationException("Capture requires the isolated profile.");
        Application.runInBackground = true;
        AudioListener.pause = true;
        Screen.SetResolution(1280,720,FullScreenMode.Windowed);
        deadline = Time.realtimeSinceStartup + 90;
        yield return new WaitForSecondsRealtime(1.0f);
        var menuType = Find("MenuScript").GetType();
        manager = (MonoBehaviour)menuType.Assembly.GetType("ManagerScript")
            .GetField("instance",BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static).GetValue(null);
        keyboard = InputSystem.AddDevice<Keyboard>();
        bool sweep=Environment.GetEnvironmentVariable("AWARIA_SETTINGS_SWEEP")=="1";
        if(sweep)
        {
            yield return Enter(5);
            Open(Find("MenuScript"),0);
            ActivateSubmenu(2);
            yield return new WaitForSecondsRealtime(0.55f);
        }
        foreach(var row in File.ReadAllLines(Path.Combine(destination,"batch.tsv")))
        {
            var columns = row.Split('\t');
            locale = columns[0];
            deadline = Time.realtimeSinceStartup + 120;
            var root = columns[1];
            Directory.CreateDirectory(Path.Combine(destination,locale));
            Set(manager,"directory",root);
            labels=File.ReadAllLines(Path.Combine(root,"local","m.json"));
            Set(manager,"menuTxt",labels);
            Set(manager,"chapTxt",File.ReadAllLines(Path.Combine(root,"local","ch.json")));
            Log("begin");
            if(sweep)
            {
                var menu=Find("MenuScript");
                Set(Get<Array>(menu,"submenuArray").GetValue(2),"refreshType","regular");
                Call(menu,"TotalRefresh",true,true);
                yield return new WaitForEndOfFrame();
                MeasureSettings(SettingsCore(menu,2));
                Log("complete");
                continue;
            }
            yield return MainMenu();
            yield return Gameplay(10,"01-gameplay-level-10",true);
            yield return Gameplay(8,"02-gameplay-level-08",false);
            yield return Settings();
            yield return Cutscene(root,4,3,"05-cutwire","cutscene (13)");
            yield return Cutscene(root,12,5,"06-possession","cutscene (48)");
            Log("complete");
        }
        locale=null;
        InputSystem.RemoveDevice(keyboard);
        complete=true;
        Log("completed");
        Application.Quit(0);
    }

    private IEnumerator Enter(int level)
    {
        Set(manager,"mainMenu",level==0);
        Set(manager,"subMenu",1);
        Set(manager,"nextLevel",level);
        Set(manager,"firstTransition",true);
        Set(manager,"introReady",level==10);
        Time.timeScale = 1;
        yield return SceneManager.LoadSceneAsync(level);
        yield return new WaitForSecondsRealtime(level==0 ? 1.1f : 0.8f);
        if (Active.buildIndex != level) throw new InvalidOperationException("Wrong original scene " + level);
    }

    private void Open(MonoBehaviour menu,int index)
    {
        try { Call(menu,"MenuOpenClose",index,true); }
        catch(TargetInvocationException e) when(e.InnerException is NullReferenceException &&
            e.InnerException.StackTrace.Contains("ManagerScript.AudioPause"))
        { Log("silent-profile-audio-pause"); }
    }

    private IEnumerator MainMenu()
    {
        yield return Enter(0);
        var menu=Find("MenuScript");
        if(Get<int>(menu,"currentMenu")!=1) Open(menu,1);
        yield return new WaitForSecondsRealtime(0.25f);
        yield return Save("03-main-menu",labels[4],labels[6]);
    }

    private IEnumerator Gameplay(int level,string name,bool dash)
    {
        yield return Enter(level);
        var player=Find("PlayerScript");
        var input=Resources.FindObjectsOfTypeAll<MonoBehaviour>().First(component =>
            component && component.isActiveAndEnabled && component.GetType().Name=="InputScript");
        var playerInput=Get<PlayerInput>(input,"playerInput");
        playerInput.SwitchCurrentControlScheme(playerInput.currentControlScheme,keyboard);
        var origin=player.transform.position;
        InputSystem.QueueStateEvent(keyboard,new KeyboardState(Key.D,Key.RightArrow));
        yield return new WaitForSecondsRealtime(0.5f);
        float distance=Vector3.Distance(origin,player.transform.position);
        if(distance<0.1f)
        {
            InputSystem.QueueStateEvent(keyboard,new KeyboardState(Key.W,Key.UpArrow));
            yield return new WaitForSecondsRealtime(0.5f);
            distance=Vector3.Distance(origin,player.transform.position);
        }
        if(distance<0.1f || Time.timeScale<=0 || Get<bool>(player,"inMenu") ||
            Get<bool>(player,"inCutscene") || Get<bool>(player,"inputsBlocked"))
            throw new InvalidOperationException("Player did not move in active gameplay " + level);
        Log($"movement\t{level}\t{distance.ToString("F2",CultureInfo.InvariantCulture)}");
        yield return Save(name,dash ? new[]{labels[20],labels[21]} : Array.Empty<string>());
        InputSystem.QueueStateEvent(keyboard,new KeyboardState());
        yield return null;
    }

    private IEnumerator Settings()
    {
        yield return Enter(5);
        var menu=Find("MenuScript");
        Open(menu,0);
        ActivateSubmenu(2);
        yield return new WaitForSecondsRealtime(0.6f);
        yield return new WaitForEndOfFrame();
        var core=SettingsCore(menu,2);
        bool fits=MeasureSettings(core);
        if(fits)
        {
            Log("settings-page\tgeneral");
            yield return Save("04-settings",new[]{labels[6]}.Concat(labels.Skip(9).Take(4)).ToArray());
            yield break;
        }

        // Use the game's established keyboard settings page if the default four rows collide.
        ActivateSubmenu(3);
        yield return new WaitForSecondsRealtime(0.5f);
        yield return new WaitForEndOfFrame();
        var keyboardCore=SettingsCore(menu,3);
        var keyboardLabels=keyboardCore.GetComponentsInChildren<TMP_Text>().Where(Visible).ToArray();
        var collisions=Collisions(keyboardLabels);
        Log($"settings-page\tkeyboard\t{collisions}");
        yield return Save("04-settings",labels[35],labels[36]);
    }

    private bool MeasureSettings(GameObject core)
    {
        var settingsRows=new List<KeyValuePair<TMP_Text,TMP_Text>>();
        foreach(var button in core.GetComponentsInChildren<MonoBehaviour>())
        {
            if(Field(button,"buttonText")==null || Field(button,"buttonText2")==null) continue;
            var left=Get<TMP_Text>(button,"buttonText");
            var right=Get<TMP_Text>(button,"buttonText2");
            if(left && right && labels.Skip(9).Take(4).Contains(left.text)) settingsRows.Add(new(left,right));
        }
        if(settingsRows.Count!=4) throw new InvalidOperationException("Expected four native Settings controls.");
        bool fits=true;
        foreach(var row in settingsRows)
        {
            var labelBounds=BoundsFor(row.Key);
            var valueBounds=BoundsFor(row.Value);
            float gap=valueBounds.min.x-labelBounds.max.x;
            bool fit=gap>=8 && labelBounds.min.x>=70 && valueBounds.max.x<=1280 && row.Key.textInfo.lineCount==1 && row.Value.textInfo.lineCount==1 &&
                !row.Key.isTextTruncated && !row.Value.isTextTruncated;
            Log($"settings-row\t{Array.IndexOf(labels,row.Key.text)+1}\t{gap.ToString("F1",CultureInfo.InvariantCulture)}\t{fit}");
            fits &= fit;
        }
        return fits;
    }

    private static GameObject SettingsCore(MonoBehaviour menu,int index)
    {
        var core=Get<GameObject>(Get<Array>(menu,"submenuArray").GetValue(index),"submenuCore");
        if (Get<int>(menu,"currentMenu")!=index || !core.activeInHierarchy)
            throw new InvalidOperationException("Wrong native settings submenu "+index);
        return core;
    }

    private static void ActivateSubmenu(int index)
    {
        var button=Components(Active).Single(component => component.isActiveAndEnabled &&
            component.GetType().Name=="NextMenuButton" && Get<int>(component,"nextMenu")==index);
        Call(button,"ButtonConfirm");
    }

    private IEnumerator Cutscene(string root,int level,int eventIndex,string name,string spriteName)
    {
        yield return Enter(level);
        var cutscene=Find("CutsceneScript");
        var choices=Get<Array>(cutscene,"sceneArray");
        var element=choices.GetValue(eventIndex);
        var original=File.ReadAllLines(root+Get<string>(cutscene,"txtDir"));
        if(!original.SequenceEqual(Get<string[]>(cutscene,"txt")) ||
            Get<string>(element,"type")!="next" || Get<string>(element,"achiev")!="")
            throw new InvalidOperationException("Native cutscene payload or event differs on level "+level);
        var sprite=Get<Sprite>(element,"sceneSprite");
        if(!sprite || sprite.name!=spriteName)
            throw new InvalidOperationException("Unexpected cutscene sprite in level "+level+": "+sprite?.name);
        var speaker=original[Get<int>(element,"nameLine")];
        var caption=original[Get<int>(element,"dialogueLine")];
        Set(cutscene,"currentScene",eventIndex);
        Call(cutscene,"CutsceneReady");
        Call(cutscene,"CutsceneStart");
        yield return new WaitForSecondsRealtime(1.35f);
        yield return new WaitForEndOfFrame();
        var nameText=Get<TMP_Text>(cutscene,"nameText");
        var dialogue=Get<TMP_Text>(cutscene,"dialogueText");
        var image=Get<Image>(cutscene,"scene");
        if(nameText.text!=speaker || dialogue.text!=caption || !image.isActiveAndEnabled || image.sprite!=sprite)
            throw new InvalidOperationException("Unexpected native cutscene render on level "+level);
        Log($"cutscene\t{level}\t{eventIndex}\t{dialogue.textInfo.lineCount}\t{dialogue.isTextTruncated}");
        yield return Save(name,speaker,caption);
    }

    private static bool Visible(TMP_Text text) => text && text.isActiveAndEnabled && text.color.a>0.05f &&
        text.textInfo.characterInfo.Take(text.textInfo.characterCount).Any(character=>character.isVisible);

    private static Bounds BoundsFor(TMP_Text text)
    {
        var canvas=text.GetComponentInParent<Canvas>();
        var camera=canvas.renderMode==RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera;
        var vertices=text.textInfo.characterInfo.Take(text.textInfo.characterCount).Where(c=>c.isVisible)
            .SelectMany(c=>new[]{c.bottomLeft,c.topLeft,c.bottomRight,c.topRight})
            .Select(p=>(Vector3)RectTransformUtility.WorldToScreenPoint(camera,text.transform.TransformPoint(p))).ToArray();
        var bounds=new Bounds(vertices.First(),Vector3.zero);
        foreach(var vertex in vertices) bounds.Encapsulate(vertex);
        return bounds;
    }

    private static int Collisions(TMP_Text[] texts)
    {
        var bounds=texts.Select(BoundsFor).ToArray();
        int count=0;
        for(int i=0;i<bounds.Length;i++)
            for(int j=i+1;j<bounds.Length;j++)
                if(Mathf.Min(bounds[i].max.x,bounds[j].max.x)-Mathf.Max(bounds[i].min.x,bounds[j].min.x)>4 &&
                   Mathf.Min(bounds[i].max.y,bounds[j].max.y)-Mathf.Max(bounds[i].min.y,bounds[j].min.y)>6) count++;
        return count;
    }

    private IEnumerator Save(string name,params string[] required)
    {
        yield return new WaitForEndOfFrame();
        var scene=Active;
        var active=Resources.FindObjectsOfTypeAll<TMP_Text>().Where(text=>text && text.gameObject.scene==scene && Visible(text)).ToArray();
        if(required.Any(expected=>!active.Any(text=>text.text.Contains(expected))))
            throw new InvalidOperationException("Missing localized display strings in "+name+" active "+string.Join(" | ",active.Select(t=>t.text)));
        foreach(var text in active.Where(text=>required.Any(expected=>text.text.Contains(expected))))
        {
            var bounds=BoundsFor(text);
            if(bounds.min.x < -1 || bounds.max.x > 1281 || bounds.min.y < -1 || bounds.max.y > 721 ||
                text.isTextTruncated)
                Log($"frame-edge\t{name}\t{text.name}\t{bounds.min.x:F1}\t{bounds.max.x:F1}\t{bounds.min.y:F1}\t{bounds.max.y:F1}");
        }
        var frame=ScreenCapture.CaptureScreenshotAsTexture();
        try
        {
            if(frame.width!=1280 || frame.height!=720) throw new InvalidOperationException("Wrong framebuffer geometry.");
            string file=locale+"-"+name+".png";
            string path=Path.Combine(destination,locale,file);
            File.WriteAllBytes(path+".tmp",frame.EncodeToPNG());
            File.Move(path+".tmp",path);
            Log($"capture\t{file}\t{scene.buildIndex}");
        }
        finally { Destroy(frame); }
    }

    private void OnException(string condition,string stack,LogType type)
    {
        if(complete || type!=LogType.Exception || !stack.Contains("Awaria.QA.NativeCapture")) return;
        complete=true;
        Log("failure\t"+condition+"\n"+stack);
        Application.Quit(1);
    }

    private void Update()
    {
        if(complete || deadline==0 || Time.realtimeSinceStartup<=deadline) return;
        complete=true;
        Log("deadline");
        Application.Quit(2);
    }
}

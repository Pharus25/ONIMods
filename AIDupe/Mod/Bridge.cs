using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace AIDupe
{
    /// <summary>可以原样告诉大脑的失败原因。</summary>
    internal sealed class BridgeException : Exception
    {
        internal BridgeException(string code, string message) : base(message) { Code = code; }
        internal string Code { get; }
    }

    /// <summary>把后台线程的请求排到游戏主线程执行。Unity 对象只能在主线程访问。</summary>
    internal static class MainThread
    {
        private sealed class Call
        {
            internal Func<JObject> Body;
            internal JObject Result;
            internal Exception Error;
            internal int State; // 0 等待，1 已被主线程领取，2 已放弃
            internal readonly ManualResetEventSlim Done = new ManualResetEventSlim(false);
        }

        private static readonly ConcurrentQueue<Call> Calls = new ConcurrentQueue<Call>();

        internal static JObject Run(Func<JObject> body, int timeoutMs = 5000)
        {
            var call = new Call { Body = body };
            Calls.Enqueue(call);
            if (!call.Done.Wait(timeoutMs))
            {
                // 还没被领取就放弃，保证超时的动作不会过后又偷偷执行。
                if (Interlocked.CompareExchange(ref call.State, 2, 0) == 0)
                    throw new BridgeException("game_not_ready", "游戏没有响应，可能还在主菜单、正在载入或保存。");
                call.Done.Wait();
            }
            if (call.Error is BridgeException known) throw known;
            if (call.Error != null) throw new Exception(call.Error.Message, call.Error);
            return call.Result;
        }

        internal static void Drain()
        {
            while (Calls.TryDequeue(out Call call))
            {
                if (Interlocked.CompareExchange(ref call.State, 1, 0) != 0) continue;
                try { call.Result = call.Body(); }
                catch (Exception e) { call.Error = e; }
                finally { call.Done.Set(); }
            }
        }
    }

    /// <summary>身体发生的事。大脑用长轮询来取。</summary>
    internal static class EventHub
    {
        private const int Capacity = 100;
        private static readonly object Gate = new object();
        private static readonly List<JObject> Events = new List<JObject>();
        private static long lastSeq;
        private static int waiting; // 正在等消息的大脑
        private static System.DateTime lastPoll;

        /// <summary>每次启动游戏都不同，大脑据此知道序号已经重新开始。</summary>
        internal static readonly string Epoch = Guid.NewGuid().ToString("N");

        /// <summary>大脑是否连着。两次来取之间有很短的空档，所以刚走开也算。</summary>
        internal static bool HasListener
        {
            get { lock (Gate) return waiting > 0 || System.DateTime.UtcNow - lastPoll < TimeSpan.FromSeconds(3); }
        }

        internal static void Publish(string type, string text, bool urgent = false)
        {
            lock (Gate)
            {
                Events.Add(new JObject { ["seq"] = ++lastSeq, ["type"] = type, ["text"] = text, ["urgent"] = urgent });
                if (Events.Count > Capacity) Events.RemoveAt(0);
                Monitor.PulseAll(Gate);
            }
        }

        internal static JObject WaitAfter(long after, int waitMs)
        {
            System.DateTime deadline = System.DateTime.UtcNow.AddMilliseconds(waitMs);
            lock (Gate)
            {
                waiting++;
                try
                {
                    while (lastSeq <= after)
                    {
                        int left = (int)(deadline - System.DateTime.UtcNow).TotalMilliseconds;
                        if (left <= 0 || !Monitor.Wait(Gate, left)) break;
                    }
                }
                finally
                {
                    waiting--;
                    lastPoll = System.DateTime.UtcNow;
                }
                var items = new JArray();
                foreach (JObject e in Events)
                    if ((long)e["seq"] > after) items.Add(e.DeepClone());
                return new JObject { ["epoch"] = Epoch, ["seq"] = lastSeq, ["events"] = items };
            }
        }
    }

    /// <summary>
    /// 只监听本机的 HTTP 接口。端口和令牌写在 ~/.ai-dupe/connection.json，
    /// 每次启动都会更换，只有能读到这个文件的程序才能连接。
    /// </summary>
    internal static class BridgeServer
    {
        internal const string TokenHeader = "X-AIDupe-Token";
        private const int MaxBodyBytes = 16 * 1024;
        private const int MaxPollMs = 25000;

        internal static readonly string HomeDir =
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".ai-dupe");

        private static HttpListener listener;
        private static string token;

        internal static void Start()
        {
            try
            {
                token = NewToken();
                int port = Listen();
                Directory.CreateDirectory(HomeDir);
                File.WriteAllText(Path.Combine(HomeDir, "connection.json"),
                    new JObject { ["port"] = port, ["token"] = token }.ToString());
                new Thread(AcceptLoop) { IsBackground = true, Name = "AIDupe bridge" }.Start();
                Log.Info("等待大脑连接，端口 " + port);
            }
            catch (Exception e)
            {
                Log.Warn("无法启动连接接口，AI 小人不可用：" + e);
            }
        }

        private static int Listen()
        {
            for (int attempt = 0; ; attempt++)
            {
                var probe = new TcpListener(IPAddress.Loopback, 0);
                probe.Start();
                int port = ((IPEndPoint)probe.LocalEndpoint).Port;
                probe.Stop();
                try
                {
                    listener = new HttpListener();
                    listener.Prefixes.Add("http://127.0.0.1:" + port + "/");
                    listener.Start();
                    return port;
                }
                catch (Exception) when (attempt < 4) { }
            }
        }

        private static string NewToken()
        {
            var bytes = new byte[32];
            using (var random = RandomNumberGenerator.Create()) random.GetBytes(bytes);
            return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
        }

        private static void AcceptLoop()
        {
            while (listener.IsListening)
            {
                HttpListenerContext context;
                try { context = listener.GetContext(); }
                catch (Exception) { if (!listener.IsListening) return; continue; }
                ThreadPool.QueueUserWorkItem(_ => Handle(context));
            }
        }

        private static void Handle(HttpListenerContext context)
        {
            int status = 200;
            JObject reply;
            try
            {
                if (!TokenMatches(context.Request.Headers[TokenHeader]))
                {
                    status = 401;
                    reply = Failure("unauthorized", "令牌不正确。");
                }
                else
                {
                    reply = Route(context.Request);
                    reply["ok"] = true;
                }
            }
            catch (BridgeException e) { status = 409; reply = Failure(e.Code, e.Message); }
            catch (JsonException) { status = 400; reply = Failure("bad_request", "请求不是有效的 JSON。"); }
            catch (Exception e)
            {
                status = 500;
                reply = Failure("internal", e.Message);
                Log.Warn("处理请求时出错：" + e);
            }

            try
            {
                byte[] body = Encoding.UTF8.GetBytes(reply.ToString(Formatting.None));
                context.Response.StatusCode = status;
                context.Response.ContentType = "application/json; charset=utf-8";
                context.Response.ContentLength64 = body.Length;
                context.Response.OutputStream.Write(body, 0, body.Length);
                context.Response.Close();
            }
            catch (Exception) { /* 对方已断开 */ }
        }

        private static JObject Route(HttpListenerRequest request)
        {
            switch (request.HttpMethod + " " + request.Url.AbsolutePath)
            {
                case "GET /events":
                    long.TryParse(request.QueryString["after"], out long after);
                    int.TryParse(request.QueryString["wait"], out int wait);
                    JObject events = EventHub.WaitAfter(after, Math.Max(0, Math.Min(wait, MaxPollMs)));
                    events["wantsCharacter"] = AiCharacter.Wanted;
                    events["settings"] = ModSettings.Current.ForBrain();
                    return events;
                case "POST /character":
                    return AiCharacter.Prepare(ReadBody(request));
                case "GET /state":
                    bool asked = request.QueryString["switch"] == "1";
                    return MainThread.Run(() => Controller().Describe(asked));
                case "POST /choose":
                    JObject choice = ReadBody(request);
                    int id = choice.Value<int?>("id") ?? throw new BridgeException("bad_request", "缺少任务编号 id。");
                    return MainThread.Run(() => Controller().Choose(id, choice.Value<bool?>("switch") ?? false));
                case "POST /rest":
                    int seconds = ReadBody(request).Value<int?>("seconds") ?? throw new BridgeException("bad_request", "缺少时间 seconds。");
                    return MainThread.Run(() => Controller().Rest(seconds));
                case "POST /say":
                    JObject speech = ReadBody(request);
                    return MainThread.Run(() => Controller().Say(speech.Value<string>("text"), speech.Value<bool?>("help") ?? false));
                default:
                    throw new BridgeException("not_found", "没有这个接口。");
            }
        }

        private static AIDupeController Controller() =>
            AIDupeController.Instance != null
                ? AIDupeController.Instance
                : throw new BridgeException("no_colony", "还没有载入殖民地。");

        private static JObject ReadBody(HttpListenerRequest request)
        {
            if (request.ContentLength64 < 0 || request.ContentLength64 > MaxBodyBytes)
                throw new BridgeException("bad_request", "请求内容过长或缺少长度。");
            using (var reader = new StreamReader(request.InputStream, Encoding.UTF8))
                return JObject.Parse(reader.ReadToEnd());
        }

        private static bool TokenMatches(string given)
        {
            if (given == null || given.Length != token.Length) return false;
            int diff = 0;
            for (int i = 0; i < token.Length; i++) diff |= given[i] ^ token[i];
            return diff == 0;
        }

        private static JObject Failure(string code, string message) =>
            new JObject { ["ok"] = false, ["code"] = code, ["message"] = message };
    }
}

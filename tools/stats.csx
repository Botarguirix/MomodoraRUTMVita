// Estadisticas de recursos (no extrae contenido del juego)
using System.Linq;
using UndertaleModLib.Models;
EnsureDataLoaded();
var g = Data.GeneralInfo;
Console.WriteLine($"ventana {g.DefaultWindowWidth}x{g.DefaultWindowHeight}");
foreach (var r in Data.Rooms.Take(0)) {}
long rgba = 0;
foreach (var t in Data.EmbeddedTextures) { var i = t.TextureData.Image; Console.WriteLine($"tex {i.Width}x{i.Height}"); rgba += (long)i.Width * i.Height * 4; }
Console.WriteLine($"RGBA total {rgba/1048576.0:F1} MiB");
Console.WriteLine($"audio embebido {Data.EmbeddedAudio.Sum(a => (long)a.Data.Length)/1048576.0:F1} MiB");
Console.WriteLine($"code={(Data.Code == null ? -1 : Data.Code.Count)} funcs={(Data.Functions == null ? -1 : Data.Functions.Count)}");
foreach (var s in Data.Shaders) Console.WriteLine($"shader {s.Name.Content} tipo={s.Type} fragLen={s.GLSL_ES_Fragment?.Content.Length}");
var views = Data.Rooms.Where(r => r.Views.Count > 0 && r.Views[0].Enabled).GroupBy(r => $"{r.Views[0].ViewWidth}x{r.Views[0].ViewHeight}->{r.Views[0].PortWidth}x{r.Views[0].PortHeight} speed {r.Speed}");
foreach (var v in views.OrderByDescending(v => v.Count())) Console.WriteLine($"vista {v.Key}: {v.Count()} salas");
Console.WriteLine($"instancias max por sala {Data.Rooms.Max(r => r.GameObjects.Count)}, tiles max {Data.Rooms.Max(r => r.Tiles.Count)}");

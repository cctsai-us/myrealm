// Game-HUD numbers like the Meshy designs: a filled text with a thick outline (8 offset copies behind it, so it looks the
// same on web, iOS and Android, where text strokes are not available) and an optional drop below.
import { Text, TextStyle, View } from 'react-native';

type Props = { children: string; size: number; font?: string; fill: string; stroke: string; width?: number; drop?: string; style?: TextStyle };
export default function Outlined({ children, size, font, fill, stroke, width = 2, drop, style }: Props) {
  const base: TextStyle = { fontFamily: font, fontSize: size, ...style };
  const d = [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]];
  return (
    <View>
      {drop && <Text style={[base, { position: 'absolute', color: drop, left: 0, right: 0, top: width + 1 }]}>{children}</Text>}   {/* left + right: as wide as the text, so a copy never wraps */}
      {d.map(([x, y], i) => <Text key={i} style={[base, { position: 'absolute', color: stroke, left: x * width, right: -x * width, top: y * width }]}>{children}</Text>)}
      <Text style={[base, { color: fill }]}>{children}</Text>
    </View>
  );
}

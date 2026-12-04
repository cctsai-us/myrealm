// One player's round picture (owner 12-03), shared by every screen that shows a player (Raid, Attack, later friends,
// ranks …): her profile image when there is one (a later feature: the LINE picture only when she came from LINE and
// agreed), else a default circle with her identifier (the first two characters of her nickname, e.g. NPCs).
// Size: as tall as its box; colours from the screen's styles.avatar (edited on the admin site), never in code.
import { Image, Text, View } from 'react-native';
import { assetUrl } from './api';

export type AvatarStyle = { bg?: string; ring?: string; text?: string };   // screen styles.avatar

export default function Avatar({ name, picture, style }: { name?: string | null; picture?: string | null; style?: AvatarStyle }) {
  const id = (name ?? '').trim().slice(0, 2).toUpperCase();          // her identifier in the default circle
  return (
    <View style={{ height: '100%', aspectRatio: 1, borderRadius: 999, overflow: 'hidden', alignItems: 'center', justifyContent: 'center',
      backgroundColor: style?.bg, borderWidth: 2, borderColor: style?.ring }}>
      {picture
        ? <Image source={{ uri: assetUrl(picture)! }} resizeMode="cover" style={{ width: '100%', height: '100%' }} />   // her profile image
        : <Text numberOfLines={1} adjustsFontSizeToFit style={{ color: style?.text, fontWeight: '800', fontSize: 16 }}>{id}</Text>}
    </View>
  );
}

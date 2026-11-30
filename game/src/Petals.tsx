// Falling sakura petals over the stage (Japanese theme effect, as file (5).html): a few looping petals, no layout cost.
import { useEffect, useRef } from 'react';
import { Animated, Easing, StyleSheet, View } from 'react-native';

function Petal({ i }: { i: number }) {
  const y = useRef(new Animated.Value(0)).current;
  const left = `${(i * 37) % 100}%` as const, size = 7 + ((i * 13) % 9), dur = 3500 + ((i * 700) % 2500);
  useEffect(() => {
    const run = () => { y.setValue(0); Animated.timing(y, { toValue: 1, duration: dur, delay: (i * 400) % 3000, easing: Easing.linear, useNativeDriver: true }).start(run); };
    run();
  }, []);
  return <Animated.View style={{ position: 'absolute', left, top: -20, width: size, height: size * 1.4, backgroundColor: '#ffb7c5', opacity: 0.75,
    borderTopLeftRadius: size, borderBottomRightRadius: size,
    transform: [{ translateY: y.interpolate({ inputRange: [0, 1], outputRange: [0, 900] }) }, { translateX: y.interpolate({ inputRange: [0, 1], outputRange: [0, 70] }) },
                { rotate: y.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '720deg'] }) }] }} />;
}
export default function Petals() {
  return <View pointerEvents="none" style={StyleSheet.absoluteFill}>{Array.from({ length: 14 }, (_, i) => <Petal key={i} i={i} />)}</View>;
}

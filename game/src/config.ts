// Where the API lives. Web (LINE MINI App): same origin (''); native apps: the full domain (EXPO_PUBLIC_API_BASE).
import { Platform } from 'react-native';
export const API = process.env.EXPO_PUBLIC_API_BASE ?? (Platform.OS === 'web' ? '' : 'https://mymaid-dev1.yoii.ai');

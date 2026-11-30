import Taro from '@tarojs/taro';
import { View, Text } from '@tarojs/components';
import { ReactNode, useMemo } from 'react';
import { Icon } from './Icon';
import './NavBar.scss';

interface NavBarProps {
  title?: string;
  showBack?: boolean;
  onBack?: () => void;
  leftSlot?: ReactNode;
  rightSlot?: ReactNode;
  transparent?: boolean;
}

export function NavBar({
  title,
  showBack = false,
  onBack,
  leftSlot,
  rightSlot,
  transparent = false,
}: NavBarProps) {
  const metrics = useMemo(() => {
    try {
      const win = Taro.getWindowInfo();
      const menu = Taro.getMenuButtonBoundingClientRect();
      const statusH = win.statusBarHeight || 20;
      const barH = Math.max(44, (menu.top - statusH) * 2 + menu.height);
      const capsuleReserve = Math.max(96, win.windowWidth - menu.left + 8);
      return { statusH, barH, capsuleReserve };
    } catch {
      return { statusH: 20, barH: 44, capsuleReserve: 100 };
    }
  }, []);

  const handleBack = () => {
    if (onBack) {
      onBack();
      return;
    }
    const pages = Taro.getCurrentPages();
    if (pages.length > 1) {
      Taro.navigateBack();
    } else {
      Taro.switchTab({ url: '/pages/home/index' });
    }
  };

  return (
    <View className={`zj-nav-wrap ${transparent ? 'zj-nav-clear' : ''}`}>
      <View style={{ height: `${metrics.statusH}px` }} />
      <View
        className="zj-nav-bar"
        style={{ height: `${metrics.barH}px`, paddingRight: `${metrics.capsuleReserve}px` }}
      >
        <View className="zj-nav-left">
          {showBack ? (
            <View className="zj-nav-back" onClick={handleBack} hoverClass="zj-nav-hover">
              <Icon name="arrow-left" size={20} color="#1d1e20" />
            </View>
          ) : null}
          {leftSlot}
          {title ? <Text className="zj-nav-title">{title}</Text> : null}
        </View>
        {rightSlot ? <View className="zj-nav-right">{rightSlot}</View> : null}
      </View>
    </View>
  );
}

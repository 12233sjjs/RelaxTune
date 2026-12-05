#pragma once
#import <Foundation/Foundation.h>
NSString *RTBridgeJBRoot(NSString *path);
#define jbroot(path) RTBridgeJBRoot(path)

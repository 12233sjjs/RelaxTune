#pragma once
#import <Foundation/Foundation.h>
@interface PSSpecifier : NSObject
@property(nonatomic, strong) NSMutableDictionary *properties;
- (id)propertyForKey:(NSString *)key;
@end

"""Print starter values only. This tool cannot recover changed passwords."""
def display(key=None):
    print('Default WEB password: freecut123')
    print('Default SETUP password: setup1234')
    print('Previously changed passwords remain in effect.')
if __name__=='__main__':
    display()

import main
def test_signal():
    assert main.signal(main.CONFIG['kind'],[100.0]*80) in (0,1)
    assert main.ema([1,2,3],2)>1
if __name__=='__main__':
    test_signal(); print('ok')
